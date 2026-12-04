"""Checkpointed original historical layer acquisition by ordered pagination."""
from pathlib import Path
import requests,json,csv,hashlib,time,sys,gc
import numpy as np
import shapely
from shapely.geometry import shape
from shapely import STRtree,union_all
from pyproj import Transformer
D=Path(__file__).parent;out=D/'historical_series';out.mkdir(exist_ok=True)
cache=D/'historical_page_cache';cache.mkdir(exist_ok=True)
B='https://licancabur.subtel.gob.cl/server/rest/services'
S=requests.Session();S.headers['User-Agent']='TechScope-Chile public research'
T=Transformer.from_crs(4326,6933,always_xy=True).transform
def get(u,p):
 r=S.get(u,params=p,timeout=(15,90));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(str(j['error'])[:250])
 return j,r.content
def parts(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for p in g.geoms:yield from parts(p)
def project(g):
 a=shapely.transform(np.array(list(parts(g)),dtype=object),T,interleaved=False)
 bad=~shapely.is_valid(a)
 if bad.any():a=np.concatenate((a[~bad],np.array([p for x in shapely.make_valid(a[bad]) for p in parts(x)],dtype=object)))
 return a[~shapely.is_empty(a)]
boundary=D/'chile_communes.geojson';raw=boundary.read_bytes()
communes={str(f['properties']['commune_code']).zfill(5):union_all(project(shape(f['geometry']))) for f in json.loads(raw)['features']}
assert len(communes)==345
def run(period,op,tech,service,lid):
 stem=f'{op}_{tech.lower()}_{period}';p=out/(stem+'.csv');md=p.with_suffix('.metadata.json')
 if p.exists() and md.exists():return
 u=f'{B}/{service}/MapServer/{lid}'
 m,_=get(u,{'f':'json'});assert m['geometryType']=='esriGeometryPolygon' and 'Query' in m['capabilities']
 key=next(f['name'] for f in m['fields'] if f['type']=='esriFieldTypeOID')
 count=get(u+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'})[0]['count']
 j,_=get(u+'/query',{'where':'1=1','returnIdsOnly':'true','f':'json'});ids=sorted(j['objectIds'])
 assert len(ids)==len(set(ids))==count
 idhash=hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest()
 folder=cache/f'{stem}_{idhash[:12]}';folder.mkdir(exist_ok=True)
 batch=min(2000,m.get('maxRecordCount',1000))
 print('BEGIN',stem,count,'batch',batch,flush=True)
 manifest=[]
 for start in range(0,count,batch):
  expected=ids[start:start+batch];f=folder/f'{start:08}.geojson'
  if f.exists():raw=f.read_bytes();j=json.loads(raw)
  else:
   # Split a failed page into smaller documented public pagination requests.
   def fetch(offset,ids):
    params={'where':'1=1','outFields':key,'returnGeometry':'true','outSR':4326,'orderByFields':key+' ASC','resultOffset':offset,'resultRecordCount':len(ids),'f':'geojson'}
    try:
     x,b=get(u+'/query',params)
     assert len(x['features'])==len(ids) and sorted(v['properties'][key] for v in x['features'])==ids
     return x,b
    except requests.HTTPError as exc:
     if exc.response.status_code!=500 or len(ids)<=25:raise
     mid=len(ids)//2;print('SPLIT',stem,offset,len(ids),flush=True);time.sleep(.5)
     left,lr=fetch(offset,ids[:mid]);right,rr=fetch(offset+mid,ids[mid:])
     j={'type':'FeatureCollection','features':left['features']+right['features']}
     j['source_subresponses_sha256']=[hashlib.sha256(lr).hexdigest(),hashlib.sha256(rr).hexdigest()]
     return j,json.dumps(j,separators=(',',':')).encode('utf8')
   j,raw=fetch(start,expected)
  assert len(j['features'])==len(expected) and sorted(x['properties'][key] for x in j['features'])==expected,(stem,start,len(j['features']),len(expected))
  assert all(x['geometry'] is not None for x in j['features'])
  if not f.exists():
   temp=f.with_suffix('.tmp');temp.write_bytes(raw);temp.replace(f)
  manifest.append({'start':start,'count':len(expected),'sha256_cached_response':hashlib.sha256(raw).hexdigest(),'response_kind':'composite_verified_pages' if 'source_subresponses_sha256' in j else 'raw_http','subresponses_sha256':j.get('source_subresponses_sha256'),'bytes':len(raw)})
  if start==0 or start%10000==0 or start+batch>=count:print('PAGE',stem,start+len(expected),count,flush=True)
  time.sleep(.2)
 assert sum(x['count'] for x in manifest)==count
 polys=[]
 for f in sorted(folder.glob('*.geojson')):
  for v in json.loads(f.read_bytes())['features']:polys.extend(parts(shape(v['geometry'])))
 a=shapely.transform(np.array(polys,dtype=object),T,interleaved=False);del polys;gc.collect()
 bad=~shapely.is_valid(a)
 if bad.any():a=np.concatenate((a[~bad],np.array([p for x in shapely.make_valid(a[bad]) for p in parts(x)],dtype=object)))
 a=a[~shapely.is_empty(a)];tree=STRtree(a)
 print('PROJECTED',stem,len(a),flush=True)
 rows=[]
 for c,g in sorted(communes.items()):
  idx=tree.query(g,predicate='intersects');area=union_all(shapely.intersection(a[idx],g)).area if len(idx) else 0.
  pct=100*area/g.area;assert -1e-8<=pct<=100+1e-6
  rows.append({'codigo_comuna':c,'operador':op,'tecnologia':tech,'periodo_nominal':period,'superficie_comunal_km2':round(g.area/1e6,6),'superficie_cubierta_km2':round(area/1e6,6),'cobertura_territorial_pct':round(min(100,max(0,pct)),6),'estado':'original_preliminar'})
  if len(rows)%100==0:print('AREA',stem,len(rows),flush=True)
 rows.append({'codigo_comuna':'12202','operador':op,'tecnologia':tech,'periodo_nominal':period,'superficie_comunal_km2':None,'superficie_cubierta_km2':None,'cobertura_territorial_pct':None,'estado':'sin_geometria'})
 with p.with_suffix('.tmp').open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 p.with_suffix('.tmp').replace(p)
 meta={'source':u,'source_count':count,'ids_sha256':idhash,'period_nominal':period,'boundary_sha256':hashlib.sha256(boundary.read_bytes()).hexdigest(),'projection':'EPSG:6933','batches':manifest,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':346,'positive_communes':sum((r['cobertura_territorial_pct'] or 0)>0 for r in rows),'limitations':'Original query without requested simplification; historical scope and completeness not homologated; not commercial or population coverage.'}
 md.write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
 print('DONE',stem,meta['positive_communes'],flush=True)
spec=[('2023-12','Movistar','3G','Coberturas_dic_2023',39)]
for a in spec:
 try:run(*a)
 except Exception as e:print('FAILED',a,type(e).__name__,str(e)[:300],flush=True)
