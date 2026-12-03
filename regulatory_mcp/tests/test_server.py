"""Functional protocol and source-traceability checks using isolated public-style fixtures."""

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path

from mcp.client import Client

from regulatory_mcp.server import _cache, _document, _search, mcp


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        for name in ("techscope", "healthscope"):
            root = Path(self.tmp.name) / name
            root.mkdir()
            (root / "manifest.json").write_text(json.dumps({"generated_at": "2026-12-03T10:00:00Z",
                "collections": {"regulations": {"record_count": 1}, "sources": {"record_count": 1}}}))
            item = {"id": "Ley 21.663", "title": "Ley Marco de Ciberseguridad", "date": "2024-04-08",
                    "summary": "Obligaciones para operadores de importancia vital",
                    "source_url": "https://www.bcn.cl/leychile/navegar?idNorma=1202434"}
            page = "https://selguetagodoy.github.io/" + ("techscope-chile" if name == "techscope" else "healthscope") + "/api/v1/regulations.json"
            (root / "regulations.json").write_text(json.dumps({"items": [item]}))
            (root / "search-index.json").write_text(json.dumps({"items": [{**item, "collection": "regulations", "page_url": page}]}))
            os.environ[name.upper() + "_API_DIR"] = str(root)
        _cache.clear()

    def tearDown(self):
        _cache.clear()
        os.environ.pop("TECHSCOPE_API_DIR", None)
        os.environ.pop("HEALTHSCOPE_API_DIR", None)
        self.tmp.cleanup()

    def test_query_retrieves_citable_document_and_limits(self):
        found = _search("techscope", "OIV", collection="regulations")
        self.assertEqual(found["total_matches"], 1)
        self.assertIn("bcn.cl", found["items"][0]["source_url"])
        self.assertEqual(_document("techscope", "regulations", "Ley 21.663")["document"]["title"], "Ley Marco de Ciberseguridad")
        with self.assertRaises(ValueError):
            _search("healthscope", "test", limit=1000)

    def test_identifier_query_rejects_partial_number_matches(self):
        root = Path(os.environ["TECHSCOPE_API_DIR"])
        items = [
            {"id": "16821-19", "title": "Proyecto de inteligencia artificial", "date": "2026-12-03",
             "summary": "Boletín 16.821-19", "source_url": "https://www.senado.cl/"},
            {"id": "ley-19903", "title": "Ley 19.903 sobre sucesiones", "date": "2026-12-03",
             "summary": "Digitalización del inventario", "source_url": "https://www.bcn.cl/"},
        ]
        data = json.loads((root / "search-index.json").read_text())
        page = data["items"][0]["page_url"]
        data["items"].extend({**item, "collection": "regulations", "page_url": page} for item in items)
        (root / "search-index.json").write_text(json.dumps(data))
        _cache.clear()
        result = _search("techscope", "16.821-19", collection="regulations")
        self.assertEqual([item["id"] for item in result["items"]], ["16821-19"])
        self.assertEqual(_search("techscope", "Ley 21.719", collection="regulations")["total_matches"], 0)
        self.assertEqual(_search("techscope", "sucesiones inteligencia", collection="regulations")["total_matches"], 0)

    def test_protocol_lists_tools_and_calls_one(self):
        async def call():
            async with Client(mcp) as client:
                tools = await client.list_tools()
                self.assertIn("get_document", [tool.name for tool in tools.tools])
                result = await client.call_tool("get_document", {"observatory": "techscope", "collection": "regulations", "identifier": "Ley 21.663"})
                self.assertFalse(result.is_error)
                self.assertIn("https://www.bcn.cl/", str(result.content))
        asyncio.run(call())


if __name__ == "__main__":
    unittest.main()
