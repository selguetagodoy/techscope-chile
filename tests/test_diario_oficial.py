import unittest
from datetime import date
from techscope.connectors.diario_oficial import parse_edition
from techscope.connectors.common import FetchError

class DiarioOficialTest(unittest.TestCase):
    def test_issuer_cve_and_section(self):
        body='<table><tr><td class="title2">Normas Particulares</td></tr><tr><td class="title3">PODER EJECUTIVO</td></tr><tr><td class="title4">MINISTERIO DE TRANSPORTES Y TELECOMUNICACIONES</td></tr><tr class="content"><td>Resolución exenta número 1.234.- Servicio de internet</td><td><a href="/publicaciones/2026/11/23/44606/01/2907953.pdf">Ver PDF (CVE-2907953)</a></td></tr></table>'
        source={"id":"diario-oficial","name":"Diario Oficial","terms":["internet"]}
        rows=parse_edition(body,source,date(2026,11,23),"https://www.diariooficial.interior.gob.cl/edicionelectronica/normas_particulares.php?date=23-11-2026&edition=44606","Normas particulares")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["instrument_number"],"1.234")
        self.assertEqual(rows[0]["gazette_section"],"Normas particulares")
        self.assertEqual(rows[0]["organization"],"MINISTERIO DE TRANSPORTES Y TELECOMUNICACIONES")
        self.assertEqual(rows[0]["cve"],"CVE-2907953")
        self.assertEqual(parse_edition(body,source,date(2026,11,24),"https://www.diariooficial.interior.gob.cl/edicionelectronica/index.php","Normas generales"),[])
    def test_empty_edition(self):
        self.assertEqual(parse_edition('<p class="nofound">No existen publicaciones</p>',{"id":"diario-oficial"},date(2026,11,29),"https://www.diariooficial.interior.gob.cl/edicionelectronica/index.php","Normas generales"),[])
    def test_unknown_page(self):
        with self.assertRaises(FetchError):
            parse_edition('<p>Service unavailable</p>',{"id":"diario-oficial"},date(2026,11,29),"https://www.diariooficial.interior.gob.cl/edicionelectronica/index.php","Normas generales")
