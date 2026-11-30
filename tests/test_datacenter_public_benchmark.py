import unittest
from techscope.storage import DATA, read_json
from techscope.sector_intelligence import datacenter_geography
class PublicBenchmarkTest(unittest.TestCase):
    def test_public_sources_and_unique_markets(self):
        b=read_json(DATA/"curated/datacenter_public_benchmark.json",{})
        rows=b["market"]["rows"]
        self.assertEqual(len({r["market"] for r in rows}),16)
        self.assertEqual(next(r for r in rows if r["market"]=="Santiago")["inventory_mw"],165.8)
        self.assertTrue(all(x["url"].startswith("https://") for x in b["metrics"]))
        self.assertNotIn("icdc_score",b)
