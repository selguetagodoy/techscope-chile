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

    def official_response(self, *, published="2024-04-08", title="LEY MARCO DE CIBERSEGURIDAD"):
        return json.dumps({
            "metadatos": {
                "id_norma": "1202434",
                "fecha_publicacion": published,
                "titulo_norma": title,
                "tipos_numeros": [{"descripcion": "Ley", "numero": "21663"}],
                "organismos": ["Ministerio del Interior"],
                "fecha_promulgacion": "2024-03-26",
                "vigencia": {"inicio_vigencia": "2025-03-01"},
                "derogado": False,
            },
            "html": [{"t": "<div class='p'>LEY MARCO DE CIBERSEGURIDAD</div>"}],
        }).encode()

    def test_fetch_returns_verified_norm_with_bcn_provenance(self):
        sparql_response = type("Response", (), {"url": "https://datos.bcn.cl/sparql"})()
        lawchile_response = type("Response", (), {
            "url": "https://servicios-leychile.bcn.cl/Navegar/get_norma_json?idNorma=1202434"
        })()
        body = json.dumps({"results": {"bindings": [self.binding]}}).encode()
        with patch.object(
            bcn_open_data,
            "get_url",
            side_effect=[(body, sparql_response), (self.official_response(), lawchile_response)],
        ) as get_url:
            rows = bcn_open_data.fetch(self.source, {}, self.now, [])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["published_at"], "2024-04-08T12:00:00Z")
        self.assertEqual(row["url"], "https://www.bcn.cl/leychile/navegar?idNorma=1202434")
        self.assertEqual(row["bcn_resource_uri"], self.binding["norma"]["value"])
        self.assertEqual(row["instrument_type"], "Ley")
        self.assertEqual(row["authority"], "Ministerio del Interior")
        self.assertEqual(row["promulgation_date"], "2024-03-26")
        self.assertEqual(row["validity_start"], "2025-03-01")
        self.assertIn("metadatos oficiales de BCN LeyChile", row["publication_date_basis"])
        query = get_url.call_args_list[0].kwargs["params"]["query"]
        self.assertIn('STR(?number) = "21663"', query)
        self.assertIn('STR(?published) = "2024-04-08"', query)
        self.assertIn("get_norma_json", get_url.call_args_list[1].args[0])

    def test_leychile_fallback_captures_norm_missing_from_open_data(self):
        sparql_response = type("Response", (), {"url": "https://datos.bcn.cl/sparql"})()
        lawchile_response = type("Response", (), {
            "url": "https://servicios-leychile.bcn.cl/Navegar/get_norma_json?idNorma=1202434"
        })()
        empty = json.dumps({"results": {"bindings": []}}).encode()
        with patch.object(
            bcn_open_data,
            "get_url",
            side_effect=[(empty, sparql_response), (self.official_response(), lawchile_response)],
        ):
            rows = bcn_open_data.fetch(self.source, {}, self.now, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["external_id"], "21663-2024-04-08")
        self.assertEqual(rows[0]["bcn_resource_uri"], "")

    def test_leychile_fallback_rejects_mismatched_publication_date(self):
        sparql_response = type("Response", (), {"url": "https://datos.bcn.cl/sparql"})()
        lawchile_response = type("Response", (), {"url": "https://servicios-leychile.bcn.cl/api"})()
        empty = json.dumps({"results": {"bindings": []}}).encode()
        with patch.object(
            bcn_open_data,
            "get_url",
            side_effect=[(empty, sparql_response), (self.official_response(published="2024-04-09"), lawchile_response)],
        ):
            with self.assertRaisesRegex(FetchError, "fecha de publicación"):
                bcn_open_data.fetch(self.source, {}, self.now, [])

    def test_fetch_fails_closed_when_no_official_norm_identifier_exists(self):
        response = type("Response", (), {"url": "https://datos.bcn.cl/sparql"})()
        body = json.dumps({"results": {"bindings": []}}).encode()
        source = {
            **self.source,
            "watch_norms": [{**self.source["watch_norms"][0], "law_id": ""}],
        }
        with patch.object(bcn_open_data, "get_url", return_value=(body, response)):
            with self.assertRaisesRegex(FetchError, "21663"):
                bcn_open_data.fetch(source, {}, self.now, [])

    def test_watch_values_are_validated_before_query(self):
        bad = {**self.source, "watch_norms": [{**self.source["watch_norms"][0], "publication_date": "not-a-date"}]}
        with self.assertRaisesRegex(FetchError, "fecha"):
            bcn_open_data.fetch(bad, {}, self.now, [])


if __name__ == "__main__":
    unittest.main()
