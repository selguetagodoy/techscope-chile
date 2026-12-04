from pathlib import Path
import requests,json,csv,hashlib,math,time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from shapely.geometry import shape
import shapely
from shapely import STRtree,union_all
from pyproj import Transformer
import numpy as np
D=Path(__file__).parent;out=D/'historical_series';out.mkdir(exist_ok=True)
B='https://licancabur.subtel.gob.cl/server/rest/services'
S=requests.Session();S.headers['User-Agent']='TechScope-Chile public research'
S.mount('https://',HTTPAdapter(max_retries=Retry(total=1,backoff_factor=2,status_forcelist=[429,502,503,504])))
T=Transformer.from_crs(4326,6933,always_xy=True).transform
def get(u,p):
 r=S.get(u,params=p,timeout=(15,65));r.raise_for_status();j=r.json()
 if 'error' in j:raise ValueError(j['error'])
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
assert len(communes)==345 and all(g.area>0 for g in communes.values())
def run(period,op,tech,service,lid,batch):
 stem=f'{op}_{tech.lower()}_{period}'
 p=out/(stem+'.csv')
 if p.exists():return
 u=f'{B}/{service}/MapServer/{lid}'
 m,_=get(u,{'f':'json'});assert m['geometryType']=='esriGeometryPolygon' and 'Query' in m['capabilities']
 j,_=get(u+'/query',{'where':'1=1','returnIdsOnly':'true','f':'json'});ids=sorted(j['objectIds'])
 count=get(u+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'})[0]['count']
 assert len(ids)==len(set(ids))==count
 print('BEGIN',stem,count,flush=True)
 # Small original geometry requests; no retries against restricted endpoints.
 polygons=[];meta=[];seen=set()
 for start in range(0,count,batch):
  b=ids[start:start+batch];j,raw=get(u+'/query',{'objectIds':','.join(map(str,b)),'outFields':m['objectIdFieldName'] if 'objectIdFieldName' in m else m.get('objectIdField','objectid'),'returnGeometry':'true','outSR':4326,'f':'geojson'})
  assert len(j['features'])==len(b) and not j.get('exceededTransferLimit')
  key=next(f['name'] for f in m['fields'] if f['type']=='esriFieldTypeOID')
  actual={f['properties'][key] for f in j['features']};assert actual==set(b) and not seen&actual;seen|=actual
  for f in j['features']:
   assert f['geometry'] is not None
   polygons.extend(project(shape(f['geometry'])))
  meta.append({'start':start,'count':len(b),'sha256_http':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
  if start==0 or start+batch>=count or start%1000==0:print('FETCH',stem,start+len(b),count,flush=True)
 assert len(seen)==count
 poly=np.array(polygons,dtype=object);tree=STRtree(poly)
 rows=[]
 for c,g in sorted(communes.items()):
  idx=tree.query(g,predicate='intersects')
  covered=union_all(shapely.intersection(poly[idx],g)).area if len(idx) else 0.
  pct=100*covered/g.area
  assert -1e-8<=pct<=100+1e-6
  rows.append({'codigo_comuna':c,'operador':op,'tecnologia':tech,'periodo_nominal':period,'superficie_comunal_km2':round(g.area/1e6,6),'superficie_cubierta_km2':round(covered/1e6,6),'cobertura_territorial_pct':round(min(100,max(0,pct)),6),'estado':'original_preliminar'})
 rows.append({'codigo_comuna':'12202','operador':op,'tecnologia':tech,'periodo_nominal':period,'superficie_comunal_km2':None,'superficie_cubierta_km2':None,'cobertura_territorial_pct':None,'estado':'sin_geometria'})
 tmp=p.with_suffix('.tmp')
 with tmp.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 tmp.replace(p)
 md={'source':u,'source_count':count,'period_nominal':period,'boundary_sha256':hashlib.sha256(boundary.read_bytes()).hexdigest(),'projection':'EPSG:6933','batches':meta,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':346,'positive_communes':sum((r['cobertura_territorial_pct'] or 0)>0 for r in rows),'limitations':'Original query without requested simplification; historical scope and completeness not homologated; not commercial or population coverage.'}
 p.with_suffix('.metadata.json').write_text(json.dumps(md,indent=2)+'\n',encoding='utf8')
 print('DONE',stem,md['positive_communes'],flush=True)

with (D/'historical_totals_preflight.csv').open(encoding='utf8') as f:
 catalog=list(csv.DictReader(f))
selected=[r for r in catalog if r['estado_consulta']=='publica_validada' and r['estado']!='matriz_comunal_original_validada' and r['nombre'].split('_')[0] in ('Wom','Claro','Movistar') and int(r['registros_fuente'])<=16]
selected.sort(key=lambda r:(int(r['registros_fuente']),r['periodo_nominal'],r['nombre']))
for r in selected:
 op,tech,_=r['nombre'].split('_')
 try:run(r['periodo_nominal'],op,tech,r['servicio'],int(r['capa']),1 if int(r['registros_fuente'])<4 else 2)
 except Exception as e:print('FAILED',r['nombre'],type(e).__name__,str(e)[:250],flush=True)
