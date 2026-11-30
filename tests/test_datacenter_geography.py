import unittest
from techscope.sector_intelligence import datacenter_geography
class GeographyTest(unittest.TestCase):
    def test_multicommunal_and_no_fake_coordinates(self):
        rows=[{"project_id":"1","commune":"San Bernardo-Cerrillos"},{"project_id":"2","commune":"Cerrillos"},{"project_id":"3","commune":"Desconocida"}]
        features=[{"properties":{"comuna":x,"region":"Metropolitana","cut_com":str(i)},"geometry":{"type":"Polygon","coordinates":[]}} for i,x in enumerate(["San Bernardo","Cerrillos"])]
        result=datacenter_geography(rows,features)
        self.assertEqual(len(result["features"]),2)
        self.assertEqual(result["features"][0]["properties"]["project_ids"],["1","2"])
        self.assertEqual(result["features"][1]["properties"]["project_ids"],["1"])
