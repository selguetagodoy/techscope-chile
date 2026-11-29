import unittest
from datetime import datetime, timezone
from techscope.connectors.cgr_dictamenes import parse_hits
from techscope.connectors.common import FetchError

class CGRTest(unittest.TestCase):
    def test_official_link_and_date(self):
        data={"hits":{"hits":[{"_id":"OF123N26","_source":{"doc_id":"OF123N26","fecha_documento":"2026-10-02T00:00:00+00:00","materia":"Contrato de ciberseguridad","old_url":"http://172.16.0.1/private"}}]}}
        rows=parse_hits(data,{"id":"cgr-dictamenes","name":"CGR"},"ciberseguridad",datetime(2026,11,29,tzinfo=timezone.utc))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["record_type"],"dictamen")
        self.assertEqual(rows[0]["url"],"https://www.contraloria.cl/buscadorpdf/dictamenes/OF123N26/html")
        self.assertIsNone(rows[0]["published_at"])
        self.assertEqual(rows[0]["document_date"],"2026-10-02")
        self.assertTrue(rows[0]["attachments"][0]["url"].endswith("/pdf"))
    def test_bad_schema(self):
        with self.assertRaises(FetchError):
            parse_hits({"error":"unavailable"},{"id":"cgr-dictamenes"},"datos personales",datetime.now(timezone.utc))
