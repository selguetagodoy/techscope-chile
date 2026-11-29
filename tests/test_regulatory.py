import unittest,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class RegulatoryTests(unittest.TestCase):
    def test_framework(self):
        rows=json.loads((ROOT/"data/curated/regulatory_framework.json").read_text(encoding="utf8"))
        for key in ("ciberseguridad","ia-datos","economia-digital"):
            html=(ROOT/"site"/key/"index.html").read_text(encoding="utf8")
            self.assertIn("Marco regulatorio y obligaciones",html)
            for row in rows:
                if row["sector"]==key:self.assertIn(row["id"],html)
    def test_data_protection(self):
        rows=json.loads((ROOT/"data/curated/regulatory_framework.json").read_text(encoding="utf8"))
        self.assertEqual(next(r for r in rows if r["id"]=="Ley 21.719")["deadline"],"2027-10-15")
    def test_ai_stage(self):
        rows=json.loads((ROOT/"site/data/pipeline_normativo.json").read_text(encoding="utf8"))["items"]
        self.assertEqual(next(r for r in rows if r["bulletin"]=="16821-19")["stage"],3)
