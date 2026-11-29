import json,unittest
from datetime import datetime,timezone
from techscope.connectors.nic_domains import parse_series
from techscope.connectors.common import FetchError

class TestNIC(unittest.TestCase):
    def test_month_index_and_duplicate(self):
        doc={"cols":[{"label":"Fecha"},{"label":"Dominios"}],"rows":[{"c":[{"v":"Date(1997,08,01)"},{"v":786}]},{"c":[{"v":"Date(1997,09,01)"},{"v":906}]}]}
        now=datetime(2026,11,29,tzinfo=timezone.utc)
        self.assertEqual(parse_series(json.dumps(doc),now),[{"period":"1997-09","value":786},{"period":"1997-10","value":906}])
        doc["rows"].append(doc["rows"][0])
        with self.assertRaises(FetchError):parse_series(json.dumps(doc),now)
