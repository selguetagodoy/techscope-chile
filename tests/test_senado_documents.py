import unittest
from datetime import datetime,timezone
from techscope.connectors.senado_documents import parse
from techscope.editorial import automatic_documentary
class SenateDocumentsTest(unittest.TestCase):
    def test_documents(self):
        body=b"<proyectos><proyecto><descripcion><boletin>13928-07</boletin><titulo>Violencia digital</titulo></descripcion><indicaciones><indicacion><FECHA>19/08/2025</FECHA><TRAMITE>Boletin de Indicaciones</TRAMITE><LINK_INDICACION>http://www.senado.cl/doc?id=3145</LINK_INDICACION></indicacion></indicaciones><oficios><oficio><FECHA>19/08/2025</FECHA><DESCRIPCION>Remite indicaciones</DESCRIPCION><LINK_OFICIO>http://www.senado.cl/doc?id=1</LINK_OFICIO></oficio></oficios><informes><informe><FECHAINFORME>19/08/2025</FECHAINFORME><LINK_INFORME>http://www.senado.cl/doc?id=2</LINK_INFORME></informe></informes></proyecto></proyectos>"
        rows=parse(body,{"id":"senado-documentos","name":"Senado"},"13928-07",datetime(2026,11,29,tzinfo=timezone.utc),"https://tramitacion.senado.cl/wspublico/tramitacion.php?boletin=13928")
        self.assertEqual(len(rows),3)
        self.assertEqual(sum(x["record_type"]=="indicacion" for x in rows),2)
        self.assertTrue(all(automatic_documentary(x) for x in rows))
