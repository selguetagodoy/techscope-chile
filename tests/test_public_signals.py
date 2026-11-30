import unittest
from techscope.public_signals import bulletin_records, signal_card
class PublicSignalsTest(unittest.TestCase):
    def test_official_only(self):
        records=[{"source_id":"diario-oficial","published_at":"2026-11-23","url":"https://www.diariooficial.interior.gob.cl/test"},{"source_id":"press-general-df","published_at":"2026-11-23","url":"https://example.com"}]
        self.assertEqual(len(bulletin_records(records)),1)
    def test_unknown_date_uses_observation_date(self):
        row={"kind":"Gremial","sector":"IA","observed_on":"2026-11-29","published_date":None,"speaker":"A","publisher":"B","title":"T","summary":"S","url":"https://www.linkedin.com/posts/test"}
        card=signal_card(row)
        self.assertIn("Localizado: 2026-11-29",card)
        self.assertNotIn("Publicado:",card)
