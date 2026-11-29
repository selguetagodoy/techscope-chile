import sys,unittest
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from techscope.connectors.sea_coeva import parse_report
class SeaCoevaTest(unittest.TestCase):
    def test_grouped_region_and_amount(self):
        body='<table><tr><th>Dirección Regional</th><th>Nombre proyecto</th><th>Vía ingreso</th><th>MMU</th><th>Fecha coeva</th><th>Enlace</th><th>Resultado Coeva</th></tr><tr><td rowspan="2">Metropolitana</td><td>Parque Solar</td><td>DIA</td><td>10,0</td><td>17-02-2025</td><td></td><td>Aprobado</td></tr><tr><td>Data Center Test</td><td>DIA</td><td>145,2</td><td>17-02-2025</td><td><a href="https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente=123">Ver</a></td><td>Aprobado</td></tr></table>'.encode()
        result=parse_report(body,"https://www.sea.gob.cl/noticias/test",datetime(2026,11,29,tzinfo=timezone.utc))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["region"],"Metropolitana")
        self.assertEqual(result[0]["investment_usd"],145200000)
