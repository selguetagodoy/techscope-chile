"""Resume historical Movistar 3G 2023 acquisition using low-memory streaming.
Retain existing raw pages, exact source IDs and response hashes. No simplification.
This one-time acquisition does not publish or count incomplete coverage."""
from pathlib import Path
import requests,hashlib,json,time,sys
import ijson
D=Path(__file__).parent
U='https://licancabur.subtel.gob.cl/server/rest/services/Coberturas_dic_2023/MapServer/39'
S=requests.Session();S.headers['User-Agent']='TechScope-Chile public research'
def get(p):
 r=S.get(U+'/query',params=p,timeout=(15,60));r.raise_for_status()
 j=r.json();assert 'error' not in j;return j
m=S.get(U,params={'f':'json'},timeout=25).json()
oid=next(f['name'] for f in m['fields'] if f['type']=='esriFieldTypeOID')
ids=sorted(get({'where':'1=1','returnIdsOnly':'true','f':'json'})['objectIds'])
n=get({'where':'1=1','returnCountOnly':'true','f':'json'})['count']
assert len(ids)==len(set(ids))==n==11410
idhash=hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest()
folder=D/'historical_page_cache'/f'Movistar_3g_2023-12_{idhash[:12]}'
folder.mkdir(exist_ok=True)
def check(path,expected):
 seen=[]
 with path.open('rb') as f:
  for x in ijson.items(f,'features.item',use_float=True):
   assert x.get('geometry') is not None
   seen.append(x['properties'][oid])
 assert sorted(seen)==expected,(path,len(seen),len(expected))
 with path.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 return h
pages=[]
for start in range(0,8000,2000):
 p=folder/f'{start:08}.geojson';assert p.exists()
 h=check(p,ids[start:start+2000]);pages.append({'offset':start,'count':2000,'file':p.name,'sha256':h})
 print('REUSED',start+2000,n,flush=True)
def fetch(start,count):
 p=folder/f'resume_{start:08}_{count:04}.geojson'
 expected=ids[start:start+count]
 if p.exists():
  pages.append({'offset':start,'count':count,'file':p.name,'sha256':check(p,expected)});return
 tmp=p.with_suffix('.tmp')
 q={'where':'1=1','outFields':oid,'returnGeometry':'true','outSR':4326,'orderByFields':oid+' ASC','resultOffset':start,'resultRecordCount':count,'f':'geojson'}
 try:
  with S.get(U+'/query',params=q,timeout=(15,90),stream=True) as r:
   r.raise_for_status()
   with tmp.open('wb') as f:
    for chunk in r.iter_content(1024*1024):f.write(chunk)
  h=check(tmp,expected);tmp.replace(p)
  pages.append({'offset':start,'count':count,'file':p.name,'sha256':h})
  print('RECOVERED',start+count,n,'bytes',p.stat().st_size,flush=True)
 except requests.HTTPError as e:
  tmp.unlink(missing_ok=True)
  if e.response.status_code!=500 or count<=1:raise
  mid=count//2;time.sleep(1);fetch(start,mid);fetch(start+mid,count-mid)
 except Exception:
  tmp.unlink(missing_ok=True);raise
 time.sleep(.5)
for start in range(8000,n,200):fetch(start,min(200,n-start))
pages.sort(key=lambda x:x['offset']);pos=0
for x in pages:
 assert x['offset']==pos;pos+=x['count']
assert pos==n
out=folder/'acquisition_manifest.json'
out.write_text(json.dumps({'source':U,'source_count':n,'id_sha256':idhash,'pages':pages,'status':'all_source_records_acquired_not_yet_aggregated'},indent=2),encoding='utf8')
print('ACQUISITION_COMPLETE',n,len(pages),flush=True)
