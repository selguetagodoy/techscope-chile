"""Memory-bounded historical RNC acquisition; each layer gets its own immutable identity.
Public ArcGIS Query only. Original GeoJSON response, no requested simplification.
The queue is resumable and fails closed; no raw individual geometries are committed.
"""
from pathlib import Path
import csv,json,hashlib,time,sys,re,gc,os
import numpy as np,shapely,requests
from shapely.geometry import shape
from shapely import STRtree,union_all
from pyproj import Transformer
D=Path(os.environ.get("RNC_WORKDIR",Path(__file__).resolve().parents[1]))
CAT=D/'historical_catalog_audit'
OUT=D/'historical_by_source';OUT.mkdir(exist_ok=True)
CACHE=D/'historical_stream_cache';CACHE.mkdir(exist_ok=True)
S=requests.Session();S.headers['User-Agent']='TechScope-Chile public research'
T=Transformer.from_crs(4326,6933,always_xy=True).transform
boundary=D/'chile_communes.geojson';raw=boundary.read_bytes();boundary_sha=hashlib.sha256(raw).hexdigest()
assert boundary_sha=='ada06271e5f6d31e823910c9b63f20401e9076baa8ee07fcdf6a27b645d9cbe1'
def parts(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for x in g.geoms:yield from parts(x)
def project(a):
 a=shapely.transform(np.array(a,dtype=object),T,interleaved=False)
 bad=~shapely.is_valid(a)
 if bad.any():a=np.concatenate((a[~bad],np.array([p for v in shapely.make_valid(a[bad]) for p in parts(v)],dtype=object)))
 return a[~shapely.is_empty(a)]
comm={}
for f in json.loads(raw)['features']:
 c=str(f['properties']['commune_code']).zfill(5);comm[c]=union_all(project(list(parts(shape(f['geometry'])))))
assert len(comm)==345 and all(g.is_valid and g.area>0 for g in comm.values())
codes=sorted(comm);geoms=np.array([comm[c] for c in codes],dtype=object)
def get(u,p):
 r=S.get(u,params=p,timeout=(15,120));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(str(j['error'])[:250])
 return j,r.content
def atomic(p,b):
 tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_bytes(b);tmp.replace(p)
def dump(p,a):atomic(p,(json.dumps(a,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(b):return hashlib.sha256(b).hexdigest()
def run(m):
 name=m['nombre'];u=m['url'];key=m['servicio']+'__'+m['capa'];p=OUT/(key+'.csv');md=OUT/(key+'.metadata.json')
 if p.exists() and md.exists():return
 oid=next(x['name'] for x in m['fields'] if x['type']=='esriFieldTypeOID')
 ids=sorted(get(u+'/query',{'where':'1=1','returnIdsOnly':'true','f':'json'})[0]['objectIds'])
 n=m['source_count'];assert len(ids)==len(set(ids))==n
 # Recount immediately, not merely relying on catalog.
 assert get(u+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'})[0]['count']==n
 id_hash=sha(json.dumps(ids,separators=(',',':')).encode())
 folder=CACHE/f'{key}__{id_hash[:12]}';folder.mkdir(exist_ok=True)
 batch=min(1000,max(1,int(m.get('max_record_count') or 1000)))
 if n<=100:batch=min(n,8)
 print('LAYER',name,n,'batch',batch,flush=True)
 def fetch(start,expected):
  q={'where':'1=1','outFields':oid,'returnGeometry':'true','outSR':4326,'orderByFields':oid+' ASC','resultOffset':start,'resultRecordCount':len(expected),'f':'geojson'}
  try:
   j,raw=get(u+'/query',q)
   assert len(j['features'])==len(expected) and sorted(x['properties'][oid] for x in j['features'])==expected
   return j,raw
  except requests.HTTPError as e:
   if e.response.status_code!=500 or len(expected)<=1:raise
   mid=len(expected)//2;time.sleep(.5)
   l,lb=fetch(start,expected[:mid]);r,rb=fetch(start+mid,expected[mid:])
   j={'type':'FeatureCollection','features':l['features']+r['features'],'source_subresponses_sha256':[sha(lb),sha(rb)]}
   return j,json.dumps(j,separators=(',',':')).encode()
 pages=[]
 for start in range(0,n,batch):
  expected=ids[start:start+batch];f=folder/f'{start:08}.geojson';cdir=folder/f'clips_{start:08}';cdir.mkdir(exist_ok=True);done=cdir/'complete.json'
  if f.exists():raw=f.read_bytes();j=json.loads(raw)
  else:
   j,raw=fetch(start,expected);atomic(f,raw);time.sleep(.4)
  assert len(j['features'])==len(expected) and sorted(x['properties'][oid] for x in j['features'])==expected and all(x['geometry'] for x in j['features'])
  h=sha(raw);pages.append({'start':start,'count':len(expected),'sha256_cached_response':h,'response_kind':'composite_verified_pages' if 'source_subresponses_sha256' in j else 'raw_http','subresponses_sha256':j.get('source_subresponses_sha256')})
  if done.exists():
   q=json.loads(done.read_bytes());assert q['page_sha256']==h and q['boundary_sha256']==boundary_sha
   assert all(sha((cdir/(c+'.wkb')).read_bytes())==v for c,v in q['clips'].items())
   continue
  for old in cdir.glob('*.wkb'):old.unlink()
  a=project([p for x in j['features'] for p in parts(shape(x['geometry']))])
  tree=STRtree(a);clips={}
  for c,g in zip(codes,geoms):
   ix=tree.query(g,predicate='intersects')
   if len(ix):
    clip=union_all(shapely.intersection(a[ix],g))
    if not clip.is_empty and clip.area>0:
     assert clip.is_valid and clip.area<=g.area*(1+1e-7)
     w=shapely.to_wkb(clip);atomic(cdir/(c+'.wkb'),w);clips[c]=sha(w)
  dump(done,{'page_sha256':h,'boundary_sha256':boundary_sha,'clips':clips})
  del a,tree,j,raw;gc.collect()
  if start==0 or start%10000==0 or start+batch>=n:print('CLIPPED_PAGE',name,start+len(expected),n,flush=True)
 assert sum(v['count'] for v in pages)==n
 # Fold one commune at a time; union every page rather than summing overlaps.
 rows=[]
 for c in codes:
  g=comm[c];chunks=[]
  for page in pages:
   f=folder/f"clips_{page['start']:08}"/(c+'.wkb')
   if f.exists():chunks.append(shapely.from_wkb(f.read_bytes()))
  clip=union_all(chunks) if chunks else shapely.GeometryCollection()
  assert clip.is_valid and clip.area<=g.area*(1+1e-7)
  pct=min(100,max(0,100*clip.area/g.area))
  rows.append({'codigo_comuna':c,'servicio':m['servicio'],'capa':m['capa'],'nombre_capa_original':name,'periodo_catalogo':m['periodo_nominal'],'superficie_comunal_km2':round(g.area/1e6,6),'superficie_cubierta_km2':round(clip.area/1e6,6),'cobertura_territorial_pct':round(pct,6),'metodo':'geometria_original_sin_simplificacion_solicitada','estado':'original_preliminar'})
 rows.append({'codigo_comuna':'12202','servicio':m['servicio'],'capa':m['capa'],'nombre_capa_original':name,'periodo_catalogo':m['periodo_nominal'],'superficie_comunal_km2':None,'superficie_cubierta_km2':None,'cobertura_territorial_pct':None,'metodo':'sin_dato','estado':'sin_geometria'})
 tmp=p.with_suffix('.tmp')
 with tmp.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 tmp.replace(p)
 dump(md,{'source':u,'source_count':n,'ids_sha256':id_hash,'boundary_sha256':boundary_sha,'projection':'EPSG:6933','pages':pages,'rows':346,'csv_sha256':sha(p.read_bytes()),'limitations':'Full original source query without requested simplification; the individual historical layer may overlap other bands or periods. Not commercial or population coverage.'})
 print('COMPLETE_LAYER',name,sum((x['cobertura_territorial_pct'] or 0)>0 for x in rows),flush=True)
 import shutil;shutil.rmtree(folder)
reg=Path(__file__).resolve().parents[1]/'data/rnc/research-warehouse/registro_estado_capas_historicas.csv'
with reg.open(encoding='utf8') as f:processed={x['url'] for x in csv.DictReader(f) if x['estado']=='matriz_comunal_original_validada'}
# Existing workers handle these four sources; avoid duplicate simultaneous requests.
active={('Coberturas_diciembre_2022','35'),('Coberturas_dic_2023','42'),('Coberturas_dic_2023','39'),('Coberturas_dic_2023','40')}
catalog=[json.loads(p.read_bytes()) for p in CAT.glob('*.json')]
assert len(catalog)==125
pending=[m for m in catalog if m['url'] not in processed and (m['servicio'],m['capa']) not in active and m['status']=='public_metadata_count']
# Technology-total layers first, then specific bands, always keep source ID.
pending.sort(key=lambda m:(m['source_count'],m['periodo_nominal'],m['nombre']))
limit=int(sys.argv[1]) if len(sys.argv)>1 else len(pending)
shard=int(os.environ.get('RNC_SHARD','0'));shards=int(os.environ.get('RNC_SHARDS','1'))
offset=int(os.environ.get('RNC_OFFSET','30'))
selected=pending[offset:limit][shard::shards]
print('SELECTED',[(m['nombre'],m['source_count']) for m in selected],flush=True)
for m in selected:
 try:run(m)
 except requests.HTTPError as e:
  print('HTTP_FAILURE',m['nombre'],e.response.status_code,flush=True)
  dump(OUT/(m['servicio']+'__'+m['capa']+'.failure.json'),{'source':m['url'],'status':e.response.status_code,'error':str(e)[:250]})
  if e.response.status_code in (401,403,429):break
 except Exception as e:
  print('FAILED',m['nombre'],type(e).__name__,str(e)[:220],flush=True)
  dump(OUT/(m['servicio']+'__'+m['capa']+'.failure.json'),{'source':m['url'],'error':type(e).__name__+': '+str(e)[:250]})
 time.sleep(1)
print('QUEUE_CHECKPOINT',len(list(OUT.glob('*.csv'))),flush=True)
