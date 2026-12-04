from pathlib import Path
import requests,json,hashlib,time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
D=Path(__file__).parent
S=requests.Session()
S.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504])))
BASE='https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2024/FeatureServer'
def get(url,p):
 r=S.get(url,params=p,timeout=(10,60));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j
sets=[];stats=[]
for layer in (0,1):
 url=f'{BASE}/{layer}/query'
 where='MZ_BASE_CENSO=1'
 count=get(url,{'where':where,'returnCountOnly':'true','f':'json'})['count']
 seen=set();oids=set();duplicates=0;nulls=0
 for start in range(0,count,2000):
  j=get(url,{'where':where,'outFields':'OBJECTID,CUT,MANZENT','returnGeometry':'false','orderByFields':'OBJECTID ASC','resultOffset':start,'resultRecordCount':min(2000,count-start),'f':'json'})
  a=[x['attributes'] for x in j['features']]
  assert len(a)==min(2000,count-start)
  for x in a:
   oid=x['OBJECTID'];assert oid not in oids;oids.add(oid)
   k=x['MANZENT']
   if k is None:nulls+=1;continue
   assert int(k)==k and abs(k)<2**53
   key=(int(x['CUT']),int(k))
   if key in seen:duplicates+=1
   seen.add(key)
  if start%20000==0:print('layer',layer,'retrieved',len(oids),'of',count,flush=True)
  time.sleep(.12)
 assert len(oids)==count
 sets.append(seen);stats.append({'layer':layer,'rows':count,'unique_keys':len(seen),'duplicate_keys':duplicates,'null_keys':nulls})
overlap=sets[0]&sets[1]
out={'source':BASE,'scope':'MZ_BASE_CENSO=1','key':['CUT','MANZENT'],'layers':stats,'cross_layer_duplicate_keys':len(overlap),'unique_union':len(sets[0]|sets[1]),'note':'Only aggregate diagnostics; no keys published. Distinct keys do not prove polygons are spatially nonoverlapping or population universes identical.'}
(D/'census_unique_key_audit.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print('AUDIT',json.dumps(out),flush=True)
