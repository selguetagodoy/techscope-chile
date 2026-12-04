from pathlib import Path
import requests,json,math,statistics,hashlib
from pyproj import Transformer,Geod
D=Path(__file__).parent
u='https://licancabur.subtel.gob.cl/server/rest/services/Of468_Infraco_RedAcceso/MapServer/0/query'
S=requests.Session()
def get(p):
 r=S.get(u,params=p,timeout=(10,50));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j
ids=sorted(get({'where':'1=1','returnIdsOnly':'true','f':'json'})['objectIds'])
assert len(ids)==311419 and len(set(ids))==len(ids)
sample=[ids[round(i*(len(ids)-1)/99)] for i in range(100)]
j=get({'objectIds':','.join(map(str,sample)),'outFields':'objectid,st_length(shape),f_comuna','returnGeometry':'true','outSR':3857,'f':'json'})
assert len(j['features'])==100 and {x['attributes']['objectid'] for x in j['features']}==set(sample)
assert j['spatialReference']['latestWkid']==3857
t=Transformer.from_crs(3857,4326,always_xy=True);geod=Geod(ellps='WGS84')
checks=[]
for x in j['features']:
 a=x['attributes'];paths=x['geometry']['paths'];projected=sum(math.hypot(b[0]-c[0],b[1]-c[1]) for p in paths for c,b in zip(p,p[1:]))
 geodesic=sum(geod.line_length(*zip(*[t.transform(*v[:2]) for v in p])) for p in paths)
 src=a['st_length(shape)']
 if src>0:checks.append({'source_m':src,'web_mercator_m':projected,'geodesic_m':geodesic,'ratio':geodesic/src,'relative_diff_projected':abs(projected-src)/src})
assert len(checks)>=95 and max(r['relative_diff_projected'] for r in checks)<1e-5
meta={'method':'100 evenly spaced source OBJECTIDs, not random; coordinates used locally and not retained in output','source':u,'sample_count':len(checks),'max_relative_difference_3857':max(r['relative_diff_projected'] for r in checks),'geodesic_ratio_min':min(r['ratio'] for r in checks),'geodesic_ratio_max':max(r['ratio'] for r in checks),'geodesic_ratio_median':statistics.median(r['ratio'] for r in checks)}
(D/'infraco_length_audit.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
print('AUDIT',json.dumps(meta),flush=True)
