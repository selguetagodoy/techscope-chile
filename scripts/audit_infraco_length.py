from pathlib import Path
import json,math
from pyproj import Transformer,Geod
D=Path(__file__).parent
j=json.loads((D/'infraco_length_sample.json').read_bytes())
print('SR',j.get('spatialReference'))
t=Transformer.from_crs(32719,4326,always_xy=True);w=Transformer.from_crs(32719,3857,always_xy=True);geod=Geod(ellps='WGS84')
for x in j['features']:
 a=x['attributes']['st_length(shape)'];paths=x['geometry']['paths']
 planar=sum(math.hypot(b[0]-a[0],b[1]-a[1]) for p in paths for a,b in zip(p,p[1:]))
 merc=sum(math.hypot(b[0]-a[0],b[1]-a[1]) for p in paths for a,b in zip([w.transform(*v[:2]) for v in p],[w.transform(*v[:2]) for v in p][1:]))
 geos=sum(geod.line_length(*zip(*[t.transform(*v[:2]) for v in p])) for p in paths)
 print(a,planar,merc,geos,'ratio',a/planar)
