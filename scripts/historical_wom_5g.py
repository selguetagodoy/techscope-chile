from pathlib import Path
import json,requests,hashlib,concurrent.futures
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services/Coberturas_dic_2023/MapServer'
# Retrieve public WOM 5G historic records, without requested generalization.
u=B+'/44/query'
S=requests.Session()
def get(p):
 r=S.get(u,params=p,timeout=(15,120));r.raise_for_status();j=r.json()
 if 'error' in j:raise ValueError(j['error'])
 return j
ids=get({'where':'1=1','returnIdsOnly':'true','f':'json'}).get('objectIds')
assert len(ids)==29 and len(set(ids))==29
print('IDS',len(ids),flush=True)
out=D/'historical_wom_5g_2023';out.mkdir(exist_ok=True)
for start in range(0,len(ids),3):
 b=sorted(ids)[start:start+3];p=out/f'batch_{start:03}.geojson'
 if p.exists():continue
 try:
  j=get({'objectIds':','.join(map(str,b)),'outFields':'objectid','returnGeometry':'true','outSR':4326,'f':'geojson'})
  assert j['type']=='FeatureCollection' and len(j['features'])==len(b) and not j.get('exceededTransferLimit')
  assert {int(x['properties']['objectid']) for x in j['features']}==set(b)
  p.write_text(json.dumps(j,separators=(',',':')),encoding='utf8')
  print('BATCH',start,len(b),p.stat().st_size,flush=True)
 except Exception as e:print('FAILED',start,type(e).__name__,str(e)[:200],flush=True)
print('COMPLETE_BATCHES',len(list(out.glob('*.geojson'))),flush=True)
