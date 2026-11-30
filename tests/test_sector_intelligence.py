import unittest
from techscope.sector_intelligence import KEYS,panel,business_record

class SectorIntelligenceTests(unittest.TestCase):
    def test_panels(self):
        self.assertEqual(len(KEYS),6)
        for key in KEYS:
            self.assertIn('data-sector="'+key+'"',panel(key))
    def test_unrecognized(self):
        self.assertEqual(panel("territorio"),"")
    def test_empty_business(self):
        self.assertFalse(business_record({"title":""}))
