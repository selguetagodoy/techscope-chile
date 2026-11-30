import unittest
from techscope.monthly_events import validated_events
class MonthlyEventTests(unittest.TestCase):
    def test_validation_and_deduplication(self):
        r={"id":"e","date":"2026-12-02","title":"Seminario","organization":"Organizador","verified_on":"2026-11-30","url":"https://example.org/event"}
        self.assertEqual(validated_events([r,r,{**r,"id":"bad","date":"unknown"},{**r,"id":"bad2","url":"javascript:alert(1)"}]),[r])

    def test_structured_candidates_are_not_confirmed(self):
        from datetime import date
        from lxml import html
        from techscope.agenda_discovery import event_rows
        tree=html.fromstring('<html><script type="application/ld+json">{"@type":"Event","name":"Seminario de inteligencia artificial","startDate":"2026-12-03T10:00:00-03:00","url":"https://example.org/eventos/ia"}</script></html>')
        rows=event_rows(tree,"https://example.org/agenda","Organizador",date(2026,11,30))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["status"],"Pendiente de confirmación")
        self.assertEqual(rows[0]["start_time"],"10:00")
