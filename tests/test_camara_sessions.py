import unittest,sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from techscope.connectors.camara_sessions import commissions,sessions

class CameraSessions(unittest.TestCase):
    def test_commission_and_future_session(self):
        self.assertEqual(commissions(b'<ComisionesColeccion><Comision><Id>42</Id><Nombre>Tecnologia</Nombre></Comision></ComisionesColeccion>',["tecnologia"]),{"42":"Tecnologia"})
        data=b'<Comision><Id>42</Id><Sesiones><SesionComision><Id>99</Id><FechaInicio>2026-12-01T10:30:00</FechaInicio><Estado><Nombre>Programada</Nombre></Estado></SesionComision><SesionComision><Id>100</Id><FechaInicio>2026-12-02T09:00:00</FechaInicio><Estado><Nombre>Suspendida</Nombre></Estado></SesionComision></Sesiones></Comision>'
        result=sessions(data,{"id":"camara-agenda"},"42","Tecnologia",datetime(2026,11,29,tzinfo=ZoneInfo("America/Santiago")),"https://opendata.camara.cl/test")
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["event_date"],"2026-12-01")
        self.assertEqual(result[0]["start_time"],"10:30")
