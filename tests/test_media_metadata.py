import unittest
from datetime import datetime,timezone
from techscope.connectors.media_metadata import metadata
class MetadataTest(unittest.TestCase):
    def test_explicit_publication_date(self):
        src={"id":"press-general-latercera","host":"latercera.com","url":"https://www.latercera.com/canal/tecnologia/","organization":"La Tercera","link_pattern":"^/tecnologia/noticia/","publication_fields":["article:published_time"],"title_suffixes":[" - La Tercera"],"terms":["ciberseguridad"]}
        body=b'<html><head><meta property="og:title" content="Chile actualiza normas de ciberseguridad - La Tercera"><meta property="article:published_time" content="2026-11-29T12:00:00Z"></head></html>'
        now=datetime(2026,11,29,18,tzinfo=timezone.utc)
        url="https://www.latercera.com/tecnologia/noticia/test/"
        self.assertEqual(metadata(body,src,url,now)["title"],"Chile actualiza normas de ciberseguridad")
        self.assertIsNone(metadata(body.replace(b"article:published_time",b"og:updated_time"),src,url,now))

    def test_official_heading_and_explicit_date(self):
        src={"id":"segpres-noticias","host":"minsegpres.gob.cl","url":"https://www.minsegpres.gob.cl/noticias","organization":"Segpres","link_pattern":"^/archivo/noticias/","publication_fields":[],"official_heading":True,"terms":["datos personales"]}
        body=b'<html><head><meta property="og:title" content="Ministerio"></head><body><h1>Proyecto de datos personales</h1><div class="date text-end">Noviembre 17, 2026 1:20 pm</div></body></html>'
        now=datetime(2026,11,29,18,tzinfo=timezone.utc)
        row=metadata(body,src,"https://www.minsegpres.gob.cl/archivo/noticias/test",now)
        self.assertEqual(row["title"],"Proyecto de datos personales")
        self.assertTrue(row["published_at"].startswith("2026-11-17"))
