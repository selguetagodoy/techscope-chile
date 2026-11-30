import unittest
from techscope.sector_intelligence import KEYS,panel,business_record,paired_share,sector_indicators

class SectorIntelligenceTests(unittest.TestCase):
    def test_panels(self):
        self.assertEqual(len(KEYS),6)
        for key in KEYS:
            self.assertIn('data-sector="'+key+'"',panel(key))
    def test_unrecognized(self):
        self.assertEqual(panel("territorio"),"")
    def test_empty_business(self):
        self.assertFalse(business_record({"title":""}))

    def test_share_pairs_only_matching_periods(self):
        data={"n":{"observations":[{"period":"2025-06","value":20},{"period":"2026-06","value":40},{"period":"2026-07","value":99}]},"d":{"observations":[{"period":"2025-06","value":100},{"period":"2026-06","value":80},{"period":"2026-08","value":100}]}}
        self.assertEqual(paired_share(data,"n","d","Share")["observations"],[{"period":"2025-06","value":20.0},{"period":"2026-06","value":50.0}])
    def test_invalid_ratios_excluded(self):
        data={"n":{"observations":[{"period":"2025","value":5},{"period":"2026","value":20}]},"d":{"observations":[{"period":"2025","value":0},{"period":"2026","value":10}]}}
        self.assertEqual(paired_share(data,"n","d","Share")["observations"],[])
    def test_empty_stats(self):
        self.assertEqual(sector_indicators({})["fixed"],{})
        self.assertEqual(sector_indicators({})["fiveg_share"]["observations"],[])

    def test_business_excludes_legislative_documents(self):
        row={"title":"Proyecto de ley sobre inversiones tecnologicas","editorial_status":"source_validated","record_type":"proyecto"}
        self.assertFalse(business_record(row))
        self.assertTrue(business_record({**row,"record_type":"noticia","title":"Empresa anuncia inversion en data center"}))

    def test_documentary_series_is_not_incident_count(self):
        from techscope.sector_intelligence import documentary_indicators
        from datetime import datetime, timezone
        a={"id":"a","source_id":"csirt-alerts","record_type":"alerta","editorial_status":"source_validated","title":"Alerta","published_at":"2026-11-21T12:00:00Z","url":"https://csirt.gob.cl/alertas/a/"}
        b={**a,"id":"b","url":a["url"]+"?utm_source=rss"}
        result=documentary_indicators([a,b],datetime(2026,11,30,12,tzinfo=timezone.utc))
        self.assertEqual(result["cyber_alerts"],[{"period":"2026-11","value":1}])
        self.assertEqual(result["ai_regulation"],[])
