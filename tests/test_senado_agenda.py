import unittest
from datetime import datetime,timezone
from techscope.connectors.senado_agenda import parse
class SenadoAgendaTest(unittest.TestCase):
    def test_date_and_subject(self):
        body='<h1>Lunes, 30 de Noviembre de 2026</h1><table><tr><th>COMISIÓN:</th><td><strong>Ciencia</strong></td></tr><tr><th>HORARIO:</th><td>10:00 a 11:00</td></tr><tr><th>MATERIA:</th><td>Inteligencia artificial</td></tr></table>'
        r=parse(body,{"id":"senado-agenda","name":"Senado","url":"https://tramitacion.senado.cl/","terms":["inteligencia artificial"]},datetime(2026,11,29,tzinfo=timezone.utc))
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["event_date"],"2026-11-30")
        self.assertIsNone(r[0]["published_at"])
