import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from techscope.connectors import browser_snapshot as bs
from techscope.connectors.common import FetchError
from techscope.pipeline import _status_template, _content_hash

NOW = datetime(2026, 11, 29, 22, 30, tzinfo=timezone.utc)
CAPTURE = datetime(2026, 11, 29, 22, 17, tzinfo=timezone.utc)
SOURCE = {"id":"camara-agenda","name":"Cámara","window_days":30,"record_type":["evento"]}
URL = "https://www.camara.cl/legislacion/comisiones/citaciones_semana.aspx"
class BrowserSnapshotTests(unittest.TestCase):
    def test_event_date_not_publication(self):
        record = {"external_id":"session-1","title":"Comisión de futuro","url":URL,"record_type":"evento","event_date":"2026-12-01","published_at":"2026-12-01"}
        with patch.object(bs,"_read_snapshot",return_value=({},URL,CAPTURE,[record],["camara.cl"])):
            actual=bs._records(SOURCE,NOW)[0]
        self.assertIsNone(actual["published_at"])
        self.assertEqual(actual["event_date"],"2026-12-01")
        self.assertEqual(actual["browser_capture_at"],"2026-11-29T22:17:00Z")
    def test_future_publication_rejected(self):
        self.assertTrue(bs._publication_after_capture("2026-11-30",CAPTURE))
        self.assertFalse(bs._publication_after_capture("2026-11-29",CAPTURE))
        with self.assertRaises(FetchError):
            bs._publication_after_capture("2026-99-99",CAPTURE)
    def test_host_and_credentials(self):
        for url in ("https://camara.cl.evil.example/","http://camara.cl/","https://user:secret@camara.cl/"):
            with self.subTest(url=url), self.assertRaises(FetchError):
                bs._official_url(url,["camara.cl"],"url")
    def test_status_preserves_origin(self):
        origin={"last_success_method":"browser_snapshot","last_browser_capture_at":"2026-11-29T22:17:00Z"}
        row=_status_template({"id":"a","name":"A","url":URL},origin)
        self.assertEqual(row["last_success_method"],origin["last_success_method"])
        self.assertEqual(row["last_browser_capture_at"],origin["last_browser_capture_at"])
    def test_capture_timestamp_not_document_change(self):
        record={"title":"Documento","browser_capture_at":"2026-11-29T22:17:00Z"}
        self.assertEqual(_content_hash(record),_content_hash({**record,"browser_capture_at":"2026-11-29T23:17:00Z"}))
