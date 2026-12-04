from pathlib import Path
import requests,json,csv,hashlib,math,sys
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from shapely.geometry import shape
from shapely import make_valid,STRtree,union_all
from shapely.ops import transform
from pyproj import Transformer
D=Path(__file__).parent
BASE='https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2024/FeatureServer'
T=Transformer.from_crs(4326,6933,always_xy=True).transform
SESSION=requests.Session()
SESSION.mount("https://",HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504])))
def get(url,params):
 r=SESSION.get(url,params=params,timeout=(10,70));r.raise_for_status();j=r.json()
 if 'error' in j:raise ValueError(j['error'])
 return j
def parts(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for p in g.geoms:yield from parts(p)
def valid(g):
 g=transform(T,g)
 return union_all(list(parts(g if g.is_valid else make_valid(g))))
def weight(x):
 try:
  a=float(x)
  return a if math.isfinite(a) and a>=0 else None
 except (ValueError,TypeError):return None
def census(c):
 features=[]
 for i in (0,1):
  u=f'{BASE}/{i}/query'
  ids=get(u,{'where':f'CUT={int(c)}','returnIdsOnly':'true','f':'json'}).get('objectIds') or []
  assert len(set(ids))==len(ids)
  print(c,i,len(ids),flush=True)
  for start in range(0,len(ids),250):
   batch=sorted(ids)[start:start+250]
   data=get(u,{'where':f'CUT={int(c)}','orderByFields':'OBJECTID ASC','resultOffset':start,'resultRecordCount':len(batch),'outFields':'OBJECTID,CUT,MANZENT,n_per,n_vp,MZ_BASE_CENSO','returnGeometry':'true','outSR':4326,'f':'geojson'})
   assert len(data['features'])==len(batch)
   assert {x['properties']['OBJECTID'] for x in data['features']}==set(batch)
   features.extend(data['features'])
 seen=set(); rows=[]; n_bad=0
 for f in features:
  p=f['properties']; key=p['MANZENT']
  assert int(p['CUT'])==int(c)
  if p['MZ_BASE_CENSO']!=1:continue
  assert key is not None and key not in seen,(c,key)
  seen.add(key)
  pop=weight(p['n_per']);viv=weight(p['n_vp'])
  if f['geometry'] is None:n_bad+=1;continue
  g=valid(shape(f['geometry']))
  if g.is_empty or g.area<=0:n_bad+=1;continue
  rows.append((g,pop,viv))
 assert rows and n_bad==0
 return rows,len(features)
p=D/'Claro_5G_jun25_RNC.geojson'
raw=p.read_bytes()
polygons=[]
for part in parts(shape(json.loads(raw)['features'][0]['geometry'])):
 polygons.extend(parts(valid(part)))
tree=STRtree(polygons)
out=[]
for c in (sys.argv[1:] or ['01403','08314','13101']):
 rows,n=census(c)
 totals=[sum(w or 0 for _,*weights in rows for w in [weights[i]]) for i in (0,1)]
 lower=[0.,0.]; upper=[0.,0.]; estimate=[0.,0.]; representative=[0.,0.]
 for g,pop,viv in rows:
  intersections=[polygons[int(i)].intersection(g) for i in tree.query(g,predicate='intersects')]
  covered=union_all(intersections) if intersections else None
  frac=0 if covered is None else min(1,max(0,covered.area/g.area))
  center=g.representative_point()
  for i,w in enumerate([pop,viv]):
   if w is None:continue
   estimate[i]+=w*frac
   lower[i]+=w*(frac>=1-1e-8)
   upper[i]+=w*(frac>0)
   representative[i]+=w*(covered is not None and covered.covers(center))
 r={'codigo_comuna':c,'operador':'Claro','tecnologia':'5G','periodo_nominal':'2025-06','unidades_geograficas':n,'unidades_tabuladas_validas':len(rows),'unidades_sin_poblacion':sum(p is None for _,p,v in rows),'unidades_sin_viviendas':sum(v is None for _,p,v in rows),'poblacion_reportada':totals[0],'viviendas_reportadas':totals[1]}
 for i,k in enumerate(('poblacion','viviendas')):
  for label,values in [('estimacion_area',estimate),('limite_inferior_geometrico',lower),('limite_superior_geometrico',upper),('estimacion_punto_interior',representative)]:
   r[k+'_'+label+'_pct']=round(values[i]/totals[i]*100,4) if totals[i]>0 else None
 out.append(r);print(json.dumps(r),flush=True)
 (D/("pilot_"+c+"_Claro_5G.json")).write_text(json.dumps(r,indent=2),encoding="utf8")
meta={'source':BASE,'layers':[0,1],'attribution':'Esri Chile, republicacion de INE Censo 2024','fields':['CUT','MANZENT','n_per','n_vp','MZ_BASE_CENSO'],'coverage_sha256':hashlib.sha256(raw).hexdigest(),'period':'2025-06 nominal','operator':'Claro','technology':'5G','method':'Area-weighted within census polygons and interior-point sensitivity; lower/upper geometric allocation scenarios, not statistical intervals. Only tabulated nonnegative values; census denominator is sum of disclosed units, not verified communal total. Source layer completeness and provenance require reconciliation with INE. No fine-grained results published.'}
(D/'piloto_censo_cobertura.json').write_text(json.dumps({'metadata':meta,'rows':out},ensure_ascii=False,indent=2),encoding='utf8')
