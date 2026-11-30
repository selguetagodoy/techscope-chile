import unittest
from datetime import datetime, timezone
from techscope.connectors.official_dated import parse_index
from techscope.editorial import attributed_media
class MediaIndexTest(unittest.TestCase):
    def test_headline_dated_and_attributed(self):
        page="""<figure><figcaption><h2><a class="d-main-card__permalink" href="/agenda-pais/agenda-digital/2026/11/27/prueba/">Chile regula inteligencia artificial</a></h2><a href="/agenda-pais/agenda-digital/2026/11/27/prueba/">Debate sectorial</a></figcaption></figure>"""
        source=dict(id="press-general-mostrador",name="El Mostrador",organization="El Mostrador",host="elmostrador.cl",link_pattern=r"/agenda-pais/agenda-digital/",mode="media_index",terms=["inteligencia artificial"],record_type="noticia")
        rows=parse_index(page,"https://www.elmostrador.cl/",source,datetime(2026,11,29,tzinfo=timezone.utc))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["title"],"Chile regula inteligencia artificial")
        self.assertEqual(rows[0]["summary"],"Debate sectorial")
        self.assertTrue(attributed_media(rows[0]))
