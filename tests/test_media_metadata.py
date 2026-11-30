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
