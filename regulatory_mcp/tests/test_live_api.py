"""Opt-in live MCP integration checks against published public API snapshots."""
import asyncio
import os
import unittest
from urllib.parse import urlsplit
from mcp.client import Client
from regulatory_mcp.server import _cache, _read, _search, _document, mcp

@unittest.skipUnless(os.getenv("MCP_LIVE_TESTS") == "1", "Live network checks are opt-in")
class LiveAPITests(unittest.TestCase):
    def setUp(self):
        self.assertFalse(os.getenv("TECHSCOPE_API_DIR"), "Live test requires public API")
        self.assertFalse(os.getenv("HEALTHSCOPE_API_DIR"), "Live test requires public API")
        _cache.clear()

    def test_public_manifests_and_exact_document_round_trip(self):
        for scope, collections in {
            "techscope": ("regulations", "data-centers", "cybersecurity", "statistics"),
            "healthscope": ("ges", "ricarte-soto", "procurement", "clinical-trials", "patents")
        }.items():
            manifest = _read(scope, "manifest.json")
            self.assertEqual(manifest["schema_version"], "1.0.0")
            self.assertTrue(manifest["generated_at"])
            for collection in collections:
                with self.subTest(scope=scope, collection=collection):
                    result = _search(scope, "", collection, limit=1)
                    self.assertEqual(result["total_matches"], manifest["collections"][collection]["record_count"])
                    self.assertTrue(result["items"], collection)
                    row = result["items"][0]
                    self.assertEqual(urlsplit(row["source_url"]).scheme, "https")
                    detail = _document(scope, collection, row["id"])
                    self.assertTrue(detail["found"])
                    self.assertEqual(detail["document"]["id"], row["id"])
                    self.assertEqual(detail["document"]["source_url"], row["source_url"])
                    print("LIVE", scope, collection, result["total_matches"], row["id"], row["source_url"], flush=True)

    def test_live_protocol_and_query(self):
        async def call():
            async with Client(mcp) as client:
                tools = await client.list_tools()
                self.assertGreaterEqual(len(tools.tools), 15)
                for name, args in [
                    ("get_data_center_projects", {"limit": 2}),
                    ("get_medicine_coverage", {"query": "fibrosis quistica", "regime": "ges", "limit": 3})
                ]:
                    result = await client.call_tool(name, args)
                    self.assertFalse(result.is_error, str(result.content))
                    print("LIVE MCP", name, str(result.content)[:2400], flush=True)
        asyncio.run(call())

if __name__ == "__main__":
    unittest.main()
