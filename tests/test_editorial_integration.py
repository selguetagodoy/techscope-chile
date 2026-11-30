import unittest
from datetime import datetime, timezone, date
from techscope.editorial import attributed_media, partition, ranked_editorial
from techscope.editorial_home import agenda_rows, agenda_html

class EditorialIntegration(unittest.TestCase):
    def record(self, **kw):
        return dict(id="p",source_id="press-special-telesemana",url="https://www.telesemana.com/blog/noticia",record_type="noticia",title="Chile aprueba proyecto de inteligencia artificial",published_at="2026-11-29T12:00:00Z",source_state="ok",**kw)
    def test_attribution(self):
        r=self.record()
        self.assertTrue(attributed_media(r))
        self.assertEqual(partition([r],{})[0][0]["editorial_status"],"attributed_media")
        self.assertFalse(attributed_media({**r,"url":"https://example.org/noticia"}))
        self.assertFalse(attributed_media({**r,"capture_method":"manual_source_index"}))
        self.assertFalse(attributed_media({**r,"published_at":None}))
        self.assertFalse(attributed_media({**r,"title":"ChatGPT integra nuevas funciones de IA en Android"}))
    def test_rank_and_deduplicate(self):
        r=self.record()
        rows=ranked_editorial([r,{**r,"id":"copy"}],datetime(2026,11,29,15,tzinfo=timezone.utc))
        self.assertEqual(len(rows),1)
        self.assertGreater(rows[0]["editorial_score"],60)
    def test_agenda(self):
        r=dict(title="Citación",event_date="2026-12-01",url="https://www.camara.cl",status="Citada")
        rows=agenda_rows([r,{**r,"agenda_active":False},{**r,"event_date":"2026-12-15"}],[],date(2026,11,30),date(2026,12,6),date(2026,11,29))
        self.assertEqual(len(rows),1)


    def test_agenda_displays_senate_subject_and_project(self):
        row=dict(title="Sesion",event_date="2026-12-01",url="https://www.senado.cl/",commission="Ciencia",summary="Inteligencia artificial",bulletin="17795-19",start_time="10:00")
        output=agenda_html([row],[],date(2026,11,30),date(2026,11,29))
        self.assertIn("Martes 01/12",output)
        self.assertIn("Inteligencia artificial",output)
        self.assertIn("prmBOLETIN=17795-19",output)
        self.assertEqual(len(agenda_rows([row,{**row,"commission":"Economia"}],[],date(2026,11,30),date(2026,12,6),date(2026,11,29))),2)

    def test_canonical_cross_section(self):
        from techscope.editorial import overlaps, exclude_covered, editorial_excerpt
        a=self.record()
        b={**a,"id":"other","url":a["url"].replace("https:","http:")+"?utm_source=rss","published_at":"2026-11-27T12:00:00Z"}
        self.assertTrue(overlaps(a,b))
        self.assertEqual(exclude_covered([b],[a]),[])
        result=ranked_editorial([a,b],datetime(2026,11,30,15,tzinfo=timezone.utc))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["published_at"],b["published_at"])
        excerpt,partial=editorial_excerpt("Primera frase completa. "+"palabra "*60,80)
        self.assertTrue(partial)
        self.assertLessEqual(len(excerpt),81)
        self.assertTrue(excerpt.endswith(("\u2026",".")))
        self.assertEqual(editorial_excerpt("Frase completa."),("Frase completa.",False))

    def test_official_csirt_and_investchile(self):
        from techscope.editorial import automatic_documentary
        a={"source_id":"csirt-alerts","record_type":"alerta","title":"Campana fraudulenta","published_at":"2026-11-27","url":"https://csirt.gob.cl/alertas/acf26-1/","source_state":"ok"}
        self.assertTrue(automatic_documentary(a))
        self.assertFalse(automatic_documentary({**a,"url":"https://example.com/alertas/acf26-1/"}))
        b={**a,"source_id":"investchile-blog","record_type":"noticia","title":"Amazon Web Services pone en marcha sus data center en Chile","url":"https://blog.investchile.gob.cl/aws"}
        self.assertTrue(automatic_documentary(b))

    def test_weekly_highlights_diverse_and_deduplicated(self):
        from techscope.editorial_home import weekly_highlights
        def row(t,typ="noticia"):
            return {"title":t,"record_type":typ,"source_id":"test"}
        rows=[row("FNE acusa a Apple por abuso de posicion dominante"),row("FNE presenta requerimiento contra Apple por posicion dominante"),row("Proyecto de data center"),row("Ley de datos personales"),row("Cumbre IA regional"),row("Alerta de vulnerabilidad","alerta"),row("Malware","alerta")]
        out=weekly_highlights(rows,10)
        self.assertEqual(len(out),5)
        self.assertEqual(sum(r["record_type"]=="alerta" for r in out),1)

    def test_political_relevance_requires_digital_policy(self):
        from techscope.editorial_home import political_relevance
        self.assertGreater(political_relevance({"title":"Gobierno anuncia reglamento de inteligencia artificial","source_id":"gobierno-noticias","record_type":"noticia"}),0)
        self.assertGreater(political_relevance({"title":"Votacion sobre datos personales","record_type":"votacion"}),0)
        self.assertEqual(political_relevance({"title":"Gobierno anuncia actividad deportiva","source_id":"gobierno-noticias","record_type":"noticia"}),0)

    def test_telecom_business_and_energy_relevance(self):
        from techscope.editorial import is_relevant, attributed_media
        r={"source_id":"press-general-df","title":"CEO de Millicom se reunirá con el Presidente Kast a nueve meses de comprar Movistar","summary":"Reunión sobre la operación en Chile","published_at":"2026-11-30","url":"https://www.df.cl/empresas/industria/millicom","record_type":"noticia","source_state":"ok"}
        self.assertTrue(attributed_media(r))
        self.assertTrue(is_relevant({"source_id":"press-special-revistaei","title":"Coordinador Eléctrico Nacional analiza conexiones de data centers"}))
        self.assertFalse(is_relevant({"source_id":"press-special-revistaei","title":"Coordinador Eléctrico Nacional analiza licitaciones de transmisión"}))

    def test_strategic_weekly_topics_separate_company_policy_and_transactions(self):
        from techscope.editorial_home import highlight_topic,strategic_relevance,weekly_highlights
        from datetime import datetime,timezone
        a={"title":"Accionistas de Entel aprueban venta de operación peruana a Millicom","record_type":"noticia","published_at":"2026-11-30","editorial_status":"attributed_media"}
        b={"title":"CEO de Millicom se reunirá con el Presidente Kast","record_type":"noticia","published_at":"2026-11-30","editorial_status":"attributed_media"}
        c={"title":"Desfase de conexión eléctrica complica inversiones en data centers de Chile","record_type":"noticia","published_at":"2026-11-30","editorial_status":"attributed_media"}
        self.assertEqual(len({highlight_topic(r) for r in [a,b,c]}),3)
        self.assertTrue(all(strategic_relevance(r)>0 for r in [a,b,c]))
        self.assertEqual(len(weekly_highlights([a,b,c],3,datetime(2026,11,30,20,tzinfo=timezone.utc))),3)
