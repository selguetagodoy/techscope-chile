import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from techscope.connectors import gobierno_digital
from techscope.connectors.common import FetchError


class GobiernoDigitalDatasetTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "id": "gobierno-digital-products",
            "url": "https://datos.gob.cl/api/3/action/package_show",
            "datastore_url": "https://datos.gob.cl/api/3/action/datastore_search",
            "package_id": "estadisticas-productos-dgd",
            "organization": "division-de-gobierno-digital",
            "dataset_url": "https://datos.gob.cl/dataset/estadisticas-productos-dgd",
            "resources": [{
                "id": "2da9b023-6070-43f1-85ec-d2508f48840e",
                "name": "ClaveÚnica - Activaciones",
                "metrics": [{"column": "cantidad", "title": "Activaciones ClaveÚnica", "unit": "activaciones"}],
            }],
        }
        self.now = datetime(2026, 11, 29, 12, 0)
        self.response = type("Response", (), {"url": "https://datos.gob.cl/api/3/action"})()
        self.package = {
            "success": True,
            "result": {
                "name": "estadisticas-productos-dgd",
                "title": "Estadísticas Productos DGD al 2026-10-31",
                "metadata_modified": "2026-11-01T08:31:49",
                "license_title": "Creative Commons Attribution",
                "organization": {"name": "division-de-gobierno-digital"},
                "resources": [{"id": self.source["resources"][0]["id"]}],
            },
        }
        self.series = {
            "success": True,
            "result": {
                "total": 4,
                "records": [
                    {"_id": 4, "mes": "2026-01-01T00:00:00", "cantidad": 16135384},
                    {"_id": 3, "mes": "2018-11-02T00:00:00", "cantidad": 3740274},
                    {"_id": 2, "mes": "2018-11-01T00:00:00", "cantidad": 3740274},
                    {"_id": 1, "mes": "2017-12-01T00:00:00", "cantidad": 2581167},
                ],
            },
        }

    def test_fetch_creates_verified_monthly_indicator_and_preserves_observation_date(self):
        replies = [
            (json.dumps(self.package).encode(), self.response),
            (json.dumps(self.series).encode(), self.response),
        ]
        with patch.object(gobierno_digital, "get_url", side_effect=replies):
            result = gobierno_digital.fetch(self.source, {}, self.now)
        self.assertEqual(result["package_id"], "estadisticas-productos-dgd")
        self.assertEqual(result["license"], "Creative Commons Attribution")
        indicator = result["indicators"][0]
        self.assertEqual(indicator["period_start"], "2017-12")
        self.assertEqual(indicator["period_end"], "2026-01")
        self.assertEqual(indicator["observations"][-1], {"period": "2026-01", "value": 16135384})
        november = [x for x in indicator["observations"] if x["period"] == "2018-11"]
        self.assertEqual(november, [{"period": "2018-11", "value": 3740274}])
        self.assertIn("2026-01", indicator["note"])

    def test_fetch_fails_on_conflicting_values_for_one_month(self):
        series = json.loads(json.dumps(self.series))
        series["result"]["total"] = 2
        series["result"]["records"] = [
            {"_id": 1, "mes": "2018-11-01T00:00:00", "cantidad": 3740274},
            {"_id": 2, "mes": "2018-11-02T00:00:00", "cantidad": 3740275},
        ]
        replies = [(json.dumps(self.package).encode(), self.response), (json.dumps(series).encode(), self.response)]
        with patch.object(gobierno_digital, "get_url", side_effect=replies):
            with self.assertRaisesRegex(FetchError, "valores divergentes"):
                gobierno_digital.fetch(self.source, {}, self.now)

    def test_fetch_rejects_a_different_publisher(self):
        package = json.loads(json.dumps(self.package))
        package["result"]["organization"]["name"] = "another-organization"
        replies = [(json.dumps(package).encode(), self.response)]
        with patch.object(gobierno_digital, "get_url", side_effect=replies):
            with self.assertRaisesRegex(FetchError, "organización"):
                gobierno_digital.fetch(self.source, {}, self.now)

    def test_unchanged_resource_requires_and_reuses_last_valid_snapshot(self):
        replies = [(json.dumps(self.package).encode(), self.response), (None, self.response)]
        previous = {"indicators": [{
            "id": "sgd-2da9b023-cantidad",
            "source_resource_id": self.source["resources"][0]["id"],
            "title": "Activaciones ClaveÚnica",
            "period_end": "2026-01",
            "observations": [{"period": "2026-01", "value": 16135384}],
        }]}
        with patch.object(gobierno_digital, "get_url", side_effect=replies):
            result = gobierno_digital.fetch(self.source, {}, self.now, previous)
        self.assertEqual(result["indicators"], previous["indicators"])


if __name__ == "__main__":
    unittest.main()
