import unittest
from techscope.source_health import public_source_status

class PublicSourceHealth(unittest.TestCase):
    def test_codes_without_private_error_text(self):
        rows=[{"status":"error","error":"HTTP 403 secret=example"},{"status":"error","error":"ConnectTimeoutError"},{"status":"error","error":"HTTP 500"},{"status":"error","error":"HTTP 429"},{"status":"unconfigured","error":"TOKEN"},{"status":"ok","error":None}]
        result=public_source_status({"sources":rows})["sources"]
        self.assertEqual([r["diagnostic_code"] for r in result],["access_restricted","timeout","upstream_error","rate_limited","access_required",None])
        self.assertTrue(all("error" not in r for r in result))
        self.assertIn("error",rows[0])
