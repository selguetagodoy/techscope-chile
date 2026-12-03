from unittest import TestCase

from techscope.subtel_release import merge_release


class SubtelReleaseTests(TestCase):
    release = {
        "period": "2026-09", "published_date": "2026-12-02",
        "source_url": "https://www.subtel.gob.cl/report.pdf",
        "monthly_points": {"subtel-fixed-internet": {"value": 4935966}},
        "rolling_traffic_eb": {"fixed": {"2026-09": 39.641}, "mobile": {"2026-09": 8.0085}},
    }

    def series(self, period):
        return {"id": "subtel-fixed-internet", "source_url": "https://www.subtel.gob.cl/series.xlsx",
                "period_end": period, "observations": [{"period": period, "value": 1}]}

    def test_adds_report_point_without_filling_intermediate_months(self):
        original = self.series("2026-06")
        fixed, fixed_traffic, mobile_traffic = merge_release([original], self.release)
        self.assertEqual([x["period"] for x in fixed["observations"]], ["2026-06", "2026-09"])
        self.assertEqual(fixed["observations"][-1]["value"], 4935966)
        self.assertEqual(fixed["historical_source_url"], original["source_url"])
        self.assertEqual(original["period_end"], "2026-06")
        self.assertEqual(fixed_traffic["frequency"], "acumulado 12 meses")
        self.assertEqual(mobile_traffic["observations"][0]["value"], 8.0085)

    def test_newer_spreadsheet_takes_precedence(self):
        original = self.series("2026-10")
        self.assertEqual(merge_release([original], self.release)[0], original)
