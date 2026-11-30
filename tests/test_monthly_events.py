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

    def test_sector_agenda_relevance(self):
        from techscope.monthly_events import sector_agenda
        row={"date":"2026-12-03","observatories":["Ciberseguridad"],"status":"Confirmado"}
        self.assertEqual(sector_agenda([row],"ciberseguridad","2026-11-30"),[row])
        self.assertEqual(sector_agenda([row],"data-centers","2026-11-30"),[])
        self.assertEqual(sector_agenda([{**row,"status":"Cancelado"}],"ciberseguridad","2026-11-30"),[])
    def test_discovery_tracks_explicit_reschedule(self):
        from techscope.agenda_discovery import merge_discovered
        from datetime import date
        old={"id":"old","date":"2026-12-01","title":"Seminario IA","organization":"U","url":"https://example.org/events/a","status":"Pendiente de confirmación"}
        new={**old,"id":"new","date":"2026-12-03","status":"Reprogramado"}
        result=merge_discovered({"old":old},[new],date(2026,11,30))
        self.assertEqual(len(result),1)
        self.assertEqual(result["old"]["date"],"2026-12-03")
        self.assertEqual(len(result["old"]["history"]),1)
