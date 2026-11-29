import unittest
from techscope.pipeline import _merge

class SourceMigrationTest(unittest.TestCase):
    def test_csirt_rss_to_api_preserves_identity(self):
        old={"id":"csirt-alerts:http://csirt.gob.cl/alertas/acf26-00001/","source_id":"csirt-alerts","url":"http://csirt.gob.cl/alertas/acf26-00001/","title":"Alerta publica","first_seen_at":"2026-10-01T00:00:00Z"}
        new={"id":"csirt-alerts:ACF26-00001","source_id":"csirt-alerts","url":"https://csirt.gob.cl/alertas/acf26-00001/","title":"Alerta publica actualizada"}
        records=[old]
        self.assertEqual(_merge(records,[new],"2026-11-29T12:00:00Z"),(0,1))
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["id"],old["id"])
        self.assertEqual(records[0]["first_seen_at"],old["first_seen_at"])
        self.assertEqual(records[0]["url"],new["url"])
