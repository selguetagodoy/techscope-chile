import unittest
from datetime import datetime, timezone
from techscope.connectors.camara_votes import parse
from techscope.editorial import automatic_documentary, ranked_editorial
class VoteTest(unittest.TestCase):
    def test_vote(self):
        body=b"<ProyectoLey><NumeroBoletin>17795-19</NumeroBoletin><Nombre>Inteligencia artificial</Nombre><Votaciones><VotacionProyectoLey><Id>1</Id><Fecha>2026-07-22T13:00:00</Fecha><Resultado>Aprobado</Resultado><TotalSi>128</TotalSi><TotalNo>2</TotalNo><TotalAbstencion>5</TotalAbstencion><TotalDispensado>0</TotalDispensado><TipoVotacionProyectoLey>General</TipoVotacionProyectoLey></VotacionProyectoLey></Votaciones></ProyectoLey>"
        rows=parse(body,{"id":"camara-votaciones","url":"https://opendata.camara.cl/x","name":"Camara"},"17795-19",datetime(2026,11,29,tzinfo=timezone.utc),"https://opendata.camara.cl/x")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["vote_totals"]["totalsi"],128)
        self.assertTrue(automatic_documentary(rows[0]))
    def test_duplicate_news_not_votes(self):
        a=dict(id="1",title="Subtel inaugura primera conexion 5G en localidad cordillerana Liucura",url="https://subtel.gob.cl/x",source_id="subtel-rss",record_type="noticia",published_at="2026-11-26T12:00:00Z")
        b={**a,"id":"2","source_id":"press-general-mostrador","url":"https://elmostrador.cl/x","title":"Inauguran primera conexion 5G en localidad cordillerana Liucura"}
        now=datetime(2026,11,29,tzinfo=timezone.utc)
        self.assertEqual(len(ranked_editorial([a,b],now)),1)
        self.assertEqual(len(ranked_editorial([a,{**b,"record_type":"votacion"}],now)),2)
