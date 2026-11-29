import unittest
from techscope.pipeline import reconcile_agenda, _merge

class AgendaSnapshotTest(unittest.TestCase):
    def test_retire_preserve_and_reactivate(self):
        rows=[{"id":"a","source_id":"senado-agenda","record_type":"evento","event_date":"2026-12-02","title":"Anterior","url":"https://senado.cl/"},{"id":"b","source_id":"senado-agenda","record_type":"evento","event_date":"2026-11-01","title":"Historica"},{"id":"c","source_id":"camara-agenda","record_type":"evento","event_date":"2026-12-02","title":"Otra camara"}]
        incoming=[]
        self.assertEqual(reconcile_agenda(rows,incoming,"senado-agenda","2026-11-29","2026-11-29T20:00:00Z"),1)
        self.assertFalse(rows[0]["agenda_active"])
        self.assertNotIn("agenda_active",rows[1])
        self.assertNotIn("agenda_active",rows[2])
        self.assertEqual(reconcile_agenda(rows,incoming,"senado-agenda","2026-11-29","2026-11-29T21:00:00Z"),0)
        new={"id":"a","source_id":"senado-agenda","record_type":"evento","event_date":"2026-12-02","title":"Restituida","url":"https://senado.cl/","agenda_active":True}
        _merge(rows,[new],"2026-11-29T22:00:00Z")
        self.assertTrue(next(x for x in rows if x["id"]=="a")["agenda_active"])
