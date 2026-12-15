import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
from techscope.connectors import rss
from techscope.connectors.common import FetchError
from techscope.editorial import attributed_media, automatic_documentary

class RSSQuality(unittest.TestCase):
    def test_atom_and_missing_date(self):
        body=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Chile inteligencia artificial</title><link rel="self" href="https://acti.cl/feed"/><link rel="alternate" href="https://acti.cl/news"/><published>2026-11-25T10:00:00Z</published></entry><entry><title>Chile inteligencia artificial</title><link href="https://acti.cl/undated"/></entry></feed>'
        state={}
        with patch.object(rss,'get_url',return_value=(body,SimpleNamespace(url='https://acti.cl/feed/'))):
            rows=rss.fetch(dict(id='guild-acti',name='ACTI',url='https://acti.cl/feed/'),state,datetime.now(timezone.utc),[])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['url'],'https://acti.cl/news')
        self.assertEqual(state['rss_diagnostics']['guild-acti']['invalid'],1)
        self.assertTrue(attributed_media(rows[0]))
    def test_xml_declaration_after_whitespace(self):
        body = b'\n  <?xml version="1.0"?><rss><channel><item><title>Chile inteligencia artificial</title><link>https://acti.cl/news</link><pubDate>Wed, 25 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>'
        with patch.object(rss, 'get_url', return_value=(body, SimpleNamespace(url='https://acti.cl/feed/'))):
            rows = rss.fetch(dict(id='guild-acti', name='ACTI', url='https://acti.cl/feed/'), {}, datetime.now(timezone.utc), [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['url'], 'https://acti.cl/news')

    def test_not_feed(self):
        with patch.object(rss,'get_url',return_value=(b'<html/>',SimpleNamespace(url='https://acti.cl/feed/'))):
            with self.assertRaises(FetchError):
                rss.fetch(dict(id='guild-acti',name='ACTI',url='https://acti.cl/feed/'),{},datetime.now(timezone.utc),[])
    def test_official_domain(self):
        row=dict(source_id='economia-noticias',url='https://www.economia.gob.cl/news',title='SERNAC informa sobre evento digital de ofertas',published_at='2026-11-27T12:00:00Z')
        self.assertTrue(automatic_documentary(row))
        self.assertFalse(automatic_documentary({**row,'url':'https://example.com/news'}))
