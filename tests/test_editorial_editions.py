import unittest
from datetime import datetime, timezone
from techscope.reports import _range_for, canonical_editions

class EditorialEditions(unittest.TestCase):
    def test_daily_window_ignores_previous_run(self):
        now=datetime(2026,11,30,1,0,tzinfo=timezone.utc)
        start,end,_=_range_for("daily",now,"2026-11-30T00:50:00Z","America/Santiago")
        self.assertEqual(start,datetime(2026,11,29,3,0,tzinfo=timezone.utc))
        self.assertEqual(end,now)
    def test_one_local_day_edition(self):
        rows=[{"kind":"daily","report_id":"20261129-2000-daily","generated_at":"2026-11-29T23:00:00Z","item_count":1},{"kind":"daily","report_id":"20261129-2010-daily","generated_at":"2026-11-29T23:10:00Z","item_count":0},{"kind":"daily","report_id":"20261129-daily","generated_at":"2026-11-30T01:00:00Z","item_count":2}]
        result=canonical_editions(rows)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["report_id"],"20261129-daily")
