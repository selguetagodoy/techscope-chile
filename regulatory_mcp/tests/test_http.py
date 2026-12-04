"""Legacy streamable HTTP compatibility with the ASGI deployment entrypoint."""
import json
import unittest
from starlette.testclient import TestClient
from regulatory_mcp.asgi import app

class HTTPTests(unittest.TestCase):
    def test_health_and_legacy_discovery(self):
        headers = {"Accept": "application/json, text/event-stream",
                   "Content-Type": "application/json",
                   "MCP-Protocol-Version": "2025-11-25"}
        with TestClient(app, base_url="http://localhost") as client:
            self.assertEqual(client.get("/health").json()["status"], "ok")
            init = client.post("/mcp", headers=headers, json={
                "jsonrpc":"2.0","id":1,"method":"initialize","params":{
                    "protocolVersion":"2025-11-25","capabilities":{},
                    "clientInfo":{"name":"deployment-test","version":"1.0"}}})
            self.assertEqual(init.status_code, 200, init.text)
            self.assertIn("result", init.json())
            listing = client.post("/mcp", headers=headers, json={
                "jsonrpc":"2.0","id":2,"method":"tools/list","params":{}})
            self.assertEqual(listing.status_code, 200, listing.text)
            tools = listing.json()["result"]["tools"]
            self.assertGreaterEqual(len(tools), 15)
            self.assertIn("get_document", {t["name"] for t in tools})
            denied = client.post("/mcp", headers={**headers, "Host":"untrusted.example"},
                                 json={"jsonrpc":"2.0","id":3,"method":"tools/list"})
            self.assertIn(denied.status_code, (400, 403, 421), denied.text)

if __name__ == "__main__":
    unittest.main()
