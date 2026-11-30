import unittest
from techscope.monthly_events import validated_events
class MonthlyEventTests(unittest.TestCase):
    def test_validation_and_deduplication(self):
        r={"id":"e","date":"2026-12-02","title":"Seminario","organization":"Organizador","verified_on":"2026-11-30","url":"https://example.org/event"}
        self.assertEqual(validated_events([r,r,{**r,"id":"bad","date":"unknown"},{**r,"id":"bad2","url":"javascript:alert(1)"}]),[r])
