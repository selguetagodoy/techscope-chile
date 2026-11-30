import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from techscope.editorial import unique_weekly
from techscope.data_dictionary import build_dictionary
class DictionaryTest(unittest.TestCase):
    def test_coverage_and_escape(self):
        with TemporaryDirectory() as tmp:
            site=Path(tmp)
            payload=build_dictionary(site,[{"id":"1","title":"<unsafe>","record_type":"norma"}],{"indicators":[{"title":"<unsafe>"}]},{"generated_at":"2026-11-29T00:00:00Z"})
            self.assertEqual(payload["record_count"],1)
            self.assertEqual(next(f for f in payload["fields"] if f["field"]=="published_at")["present"],0)
            self.assertIn("&lt;unsafe&gt;",(site/"metodologia/index.html").read_text(encoding="utf8"))
    def test_law_references_not_alerts(self):
        rows=[{"id":"do","title":"Ley número 21.855.- Modifica","record_type":"norma"},{"id":"bcn","title":"Ley 21.855 · Modificación","record_type":"norma","regulatory_item":True},{"id":"a","title":"Microsoft - Campaña Fraudulenta","record_type":"alerta"},{"id":"b","title":"Microsoft - Campaña Fraudulenta","record_type":"alerta"}]
        self.assertEqual({r["id"] for r in unique_weekly(rows)},{"bcn","a","b"})
