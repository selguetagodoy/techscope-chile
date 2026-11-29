import unittest
from unittest.mock import patch
from datetime import datetime,timezone
from techscope.connectors import official_channels
from techscope.connectors.common import FetchError
class OfficialChannelTest(unittest.TestCase):
    def test_fallback_keeps_source_and_channel_state(self):
        source={"id":"anci-news","official_alternatives":[{"connector":"rss","url":"https://anci.gob.cl/rss/noticias"},{"connector":"anci","url":"https://anci.gob.cl/api/v1/news/"}]}
        state={}
        with patch.object(official_channels.rss,"fetch",side_effect=FetchError("HTTP 403")),patch.object(official_channels.anci,"fetch",return_value=[{"id":"anci-news:1"}]) as api:
            rows=official_channels.fetch(source,state,datetime.now(timezone.utc),[])
            self.assertEqual(rows[0]["id"],"anci-news:1")
            self.assertEqual(rows[0]["retrieved_from"],source["official_alternatives"][1]["url"])
            self.assertEqual(api.call_args.args[0]["id"],"anci-news")
            self.assertEqual(len(state["official_channel_state"]),2)
    def test_failure_is_not_empty_success(self):
        source={"id":"x","official_alternatives":[{"connector":"rss","url":"https://example.org/rss"}]}
        with patch.object(official_channels.rss,"fetch",side_effect=FetchError("HTTP 403")):
            with self.assertRaises(FetchError):official_channels.fetch(source,{},datetime.now(timezone.utc),[])
    def test_empty_success_does_not_trigger_fallback(self):
        source={"id":"x","official_alternatives":[{"connector":"rss","url":"https://example.org/rss"},{"connector":"anci","url":"https://example.org/api"}]}
        with patch.object(official_channels.rss,"fetch",return_value=[]),patch.object(official_channels.anci,"fetch") as api:
            self.assertEqual(official_channels.fetch(source,{},datetime.now(timezone.utc),[]),[])
            api.assert_not_called()
