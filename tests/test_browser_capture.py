import unittest
from datetime import datetime,timezone
from techscope.browser_capture import date_from_text,make_snapshot

SOURCE={"id":"anci-news","browser_allowed_hosts":["anci.gob.cl"]}
NOW=datetime(2026,11,29,22,30,tzinfo=timezone.utc)
ROW={"title":"Una noticia publicada","url":"https://anci.gob.cl/noticias/una-noticia/","date":"19 de noviembre de 2026 a las 16:33","summary":"Texto visible"}
class BrowserCaptureTest(unittest.TestCase):
    def test_local_date(self):
        self.assertEqual(date_from_text(ROW["date"]),"2026-11-19T16:33:00-03:00")
        self.assertEqual(date_from_text("19 de junio de 2026 a las 16:33"),"2026-06-19T16:33:00-04:00")
    def test_dedup_preserves_origin(self):
        snap=make_snapshot(SOURCE,"https://anci.gob.cl/noticias/",[ROW,ROW],NOW)
        self.assertEqual(len(snap["records"]),1)
        self.assertEqual(snap["records"][0]["published_at_text"],ROW["date"])
        self.assertEqual(snap["extraction"],"visible_text")
    def test_reject_empty_and_future(self):
        with self.assertRaises(ValueError):make_snapshot(SOURCE,"https://anci.gob.cl/noticias/",[],NOW)
        with self.assertRaises(ValueError):make_snapshot(SOURCE,"https://anci.gob.cl/noticias/",[{**ROW,"date":"1 de diciembre de 2026 a las 16:33"}],NOW)
