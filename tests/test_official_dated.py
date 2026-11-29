import unittest,sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from techscope.connectors.official_dated import parse_index,dates_in
from techscope.connectors.csirt_alerts import parse_items
from techscope.connectors.common import FetchError

class OfficialIndexTests(unittest.TestCase):
    def test_sii(self):
        source={"id":"sii-resoluciones","host":"sii.cl","link_pattern":r"\.pdf$","mode":"sii","organization":"SII","record_type":"norma","terms":["contenido digital"]}
        body='<section><h5><a href="/res113.pdf">Resolución Exenta SII N° 113 del 31 de Agosto del 2026</a></h5><p>Declaración jurada de creadores de contenido digital.</p><p>Fuente: Fiscalización</p></section>'.encode()
        found=parse_index(body,"https://www.sii.cl/",source,datetime(2026,11,29,tzinfo=timezone.utc))
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["published_at"][:10],"2026-08-31")
    def test_dates(self):
        self.assertEqual(dates_in("02 nov 2026"),{"2026-11-02"})
    def test_alerts(self):
        item={"title":"Alerta de ciberseguridad","date":"2026-11-28","url":"https://anci.gob.cl/alertas/ejemplo/","code":"TEST","body":"sensitive raw payload"}
        found=parse_items({"items":[item]},{"id":"csirt-alerts","url":"https://csirt.gob.cl/api/v1/alerts/"})
        self.assertEqual(len(found),1)
        self.assertNotIn("sensitive raw payload",str(found))
