import unittest,json,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"site"
class TestGeneratedSite(unittest.TestCase):
    def test_sector_pages(self):
        for key in ("data-centers","telecomunicaciones","ciberseguridad","ia-datos","economia-digital"):
            text=(ROOT/key/"index.html").read_text(encoding="utf8")
            self.assertIn("sector-records",text)
            self.assertIn("Fuentes primarias",text)
    def test_territory_profiles(self):
        t=json.loads((ROOT/"data/statistics.json").read_text(encoding="utf8"))["territories"]
        for row in t["regions"]+t["communes"]:
            self.assertTrue((ROOT/"territorio"/str(row["territory_code"])/"index.html").is_file())
    def test_sitemap_calendar(self):
        self.assertGreater(len(ET.parse(ROOT/"sitemap.xml").getroot()),5)
        self.assertIn("BEGIN:VCALENDAR",(ROOT/"plazos.ics").read_text(encoding="utf8"))
    def test_no_false_positives(self):
        rows=json.loads((ROOT/"data/records.json").read_text(encoding="utf8"))
        for row in rows:
            self.assertNotIn("logisfashion",row["title"].casefold())
            self.assertNotIn("fiordo austral",row["title"].casefold())
if __name__=="__main__":unittest.main()
