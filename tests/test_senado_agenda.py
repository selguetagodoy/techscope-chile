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

    def test_utf8_wrong_meta_and_bulletin(self):
        body='<html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-16"></head><body><h1>Martes, 1 de Diciembre de 2026</h1><table><tr><th>COMISIÓN:</th><td><strong>Economía</strong></td></tr><tr><th>HORARIO:</th><td>09:30 a 11:00</td></tr><tr><th>MATERIA:</th><td>Plataformas de apuestas en línea <a href="/appsenado/templates/tramitacion/index.php?boletin_ini=14838-03">14838-03</a></td></tr></table></body></html>'.encode("utf-8")
        r=parse(body,{"id":"senado-agenda","name":"Senado","url":"https://tramitacion.senado.cl/","terms":["plataformas de apuestas en línea"]},datetime(2026,11,29,tzinfo=timezone.utc))
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["event_date"],"2026-12-01")
        self.assertEqual(r[0]["bulletin"],"14838-03")
        self.assertEqual(r[0]["start_time"],"09:30")
