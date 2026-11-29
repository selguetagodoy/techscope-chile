import unittest
from techscope.connectors.sec_protocols import parse
from techscope.connectors.common import FetchError

class SECProtocolsTest(unittest.TestCase):
    def test_explicit_dates(self):
        body=b'<table><tr><th>Protocolo</th><th>Producto</th><th>Fecha de cierre</th></tr><tr><td><a href="/protocolo.pdf">PE 1</a></td><td>Cargador</td><td>15/12/2026</td></tr></table>'
        rows=parse(body,"https://www.sec.cl/consulta-publica/",{"id":"sec-protocol-consultations","terms":["cargador"],"name":"SEC"})
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["event_date"],"2026-12-15")
        self.assertIsNone(rows[0]["published_at"])

    def test_unknown_structure(self):
        with self.assertRaises(FetchError):
            parse(b'<html><p>Unavailable</p></html>',"https://www.sec.cl/",{"id":"sec-protocol-consultations","terms":["cargador"],"name":"SEC"})
