import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone
from techscope.home_snapshot import build_home

class HomeSnapshotTest(unittest.TestCase):
    def test_bounded_projection_keeps_full_archive_count(self):
        records=[{"id":str(i),"source_id":"official","record_type":"noticia","title":"Documento "+str(i),"organization":"Institución","published_at":"2026-11-28T12:00:00Z","summary":"x"*600,"url":"https://example.org/"+str(i)} for i in range(80)]
        records.extend([{"id":"cgr-"+str(i),"source_id":"cgr-dictamenes","record_type":"dictamen","organization":"Contraloría","title":"Dictamen "+str(i),"document_date":"2026-11-10","url":"https://example.org/d/"+str(i)} for i in range(15)])
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"data").mkdir()
            doc=build_home(root,records,datetime(2026,11,29,12,tzinfo=timezone.utc),"America/Santiago")
            self.assertEqual(doc["record_count"],95)
            self.assertEqual(doc["cgr_count"],15)
            self.assertEqual(doc["orgs"],[("Institución",80)])
            self.assertEqual(doc["months"],[("2026-11",80)])
            self.assertEqual(len(doc["records"]),32)
            self.assertTrue((root/"data/home.json").exists())
            self.assertLess(len((root/"data/home.json").read_bytes()),50000)
