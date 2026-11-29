import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from techscope.connectors import bcn_open_data
from techscope.connectors.common import FetchError


class BcnOpenDataTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "id": "bcn-open-data",
            "name": "BCN datos abiertos",
            "url": "https://datos.bcn.cl/sparql",
            "watch_norms": [{
                "number": "21663",
                "publication_date": "2024-04-08",
                "title_contains": "LEY MARCO DE CIBERSEGURIDAD",
                "law_id": "1202434",
            }],
        }
        self.now = datetime(2026, 11, 29, tzinfo=timezone.utc)
        self.binding = {
            "norma": {"type": "uri", "value": "http://datos.bcn.cl/recurso/cl/ley/ministerio-del-interior-y-seguridad-publica/2024-04-08/21663"},
            "number": {"type": "literal", "value": "21663"},
            "title": {"type": "literal", "value": "LEY MARCO DE CIBERSEGURIDAD"},
            "published": {"type": "literal", "value": "2024-04-08"},
        }

    def test_fetch_returns_verified_norm_with_bcn_provenance(self):
        response = type("Response", (), {"url": "https://datos.bcn.cl/sparql"})()
        body = json.dumps({"results": {"bindings": [self.binding]}}).encode()
        with patch.object(bcn_open_data, "get_url", return_value=(body, response)) as get_url:
            rows = bcn_open_data.fetch(self.source, {}, self.now, [])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["published_at"], "2024-04-08T12:00:00Z")
        self.assertEqual(row["url"], "https://www.bcn.cl/leychile/navegar?idNorma=1202434")
        self.assertEqual(row["bcn_resource_uri"], self.binding["norma"]["value"])
        self.assertEqual(row["publication_date_basis"], "Fecha de publicación informada por BCN Linked Open Data")
        query = get_url.call_args.kwargs["params"]["query"]
        self.assertIn('STR(?number) = "21663"', query)
        self.assertIn('STR(?published) = "2024-04-08"', query)

    def test_fetch_fails_closed_when_expected_norm_is_missing(self):
        response = type("Response", (), {"url": "https://datos.bcn.cl/sparql"})()
        body = json.dumps({"results": {"bindings": []}}).encode()
        with patch.object(bcn_open_data, "get_url", return_value=(body, response)):
            with self.assertRaisesRegex(FetchError, "21663"):
                bcn_open_data.fetch(self.source, {}, self.now, [])

    def test_watch_values_are_validated_before_query(self):
        bad = {**self.source, "watch_norms": [{**self.source["watch_norms"][0], "publication_date": "not-a-date"}]}
        with self.assertRaisesRegex(FetchError, "fecha"):
            bcn_open_data.fetch(bad, {}, self.now, [])


if __name__ == "__main__":
    unittest.main()
