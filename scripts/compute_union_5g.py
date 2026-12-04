"""Calculate actual aggregate 5G unions from four original public geometries.
No individual locations or polygons are published."""
from pathlib import Path
import csv,json,hashlib,time,gc
import numpy as np
import shapely
from shapely import STRtree,union_all
from shapely.geometry import shape
from pyproj import Transformer
D=Path(__file__).parent
T=Transformer.from_crs(4326,6933,always_xy=True).transform
OPS=('Claro','Entel','Movistar','Wom')
cache=D/'union_5g_cache';cache.mkdir(exist_ok=True)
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
boundary_hash=hashlib.sha256(raw).hexdigest()
communes={str(f['properties']['commune_code']).zfill(5):union_all(project(shape(f['geometry']))) for f in json.loads(raw)['features']}
assert len(communes)==345
sources={}
for op in OPS:
 p=D/f'{op}_5G_jun25_RNC.geojson';raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest()
 sources[op]={'sha256':sha,'source':f'https://licancabur.subtel.gob.cl/server/rest/services/{op}_5G_jun25_RNC/MapServer/0'}
 key=cache/f'{op}_{sha[:12]}_{boundary_hash[:12]}'
 key.mkdir(exist_ok=True)
 missing=[c for c in communes if not (key/(c+'.wkb')).exists()]
 if not missing:continue
 poly=project(shape(json.loads(raw)['features'][0]['geometry']));tree=STRtree(poly)
 del raw
 print('LAYER',op,len(poly),'missing',len(missing),flush=True)
 for i,c in enumerate(missing):
  g=communes[c];ids=tree.query(g,predicate='intersects')
  a=union_all(shapely.intersection(poly[ids],g)) if len(ids) else shapely.GeometryCollection()
  assert a.is_valid and a.area<=g.area*(1+1e-8)
  dest=key/(c+'.wkb');tmp=dest.with_suffix('.tmp');tmp.write_bytes(shapely.to_wkb(a));tmp.replace(dest)
  if (i+1)%100==0:print('CLIP',op,i+1,flush=True)
 del poly,tree;gc.collect()
 print('CLIPPED',op,flush=True)
# Confirm individual areas against previously calculated originals.
ref={}
with (D/'techscope-census-research/data/rnc/rnc-original/cobertura_5g_geometria_original.csv').open(encoding='utf8') as f:
 for r in csv.DictReader(f):ref[r['codigo_comuna'],r['operador']]=r['cobertura_territorial_pct']
rows=[]
for c,g in sorted(communes.items()):
 a=[shapely.from_wkb((cache/f'{op}_{sources[op]["sha256"][:12]}_{boundary_hash[:12]}'/(c+'.wkb')).read_bytes()) for op in OPS]
 individual=[100*x.area/g.area for x in a]
 assert all(abs(x-float(ref[c,op]))<0.0001 for x,op in zip(individual,OPS)),c
 u=union_all(a);inter=a[0]
 for x in a[1:]:inter=inter.intersection(x)
 p=100*u.area/g.area;q=100*inter.area/g.area
 assert max(individual)-1e-6<=p<=min(100,sum(individual))+1e-6
 assert max(0,sum(individual)-300)-1e-6<=q<=min(individual)+1e-6
 rows.append({'codigo_comuna':c,'periodo_nominal':'2025-06','tecnologia':'5G','superficie_comunal_km2':round(g.area/1e6,6),'union_4_operadores_pct':round(min(100,max(0,p)),6),'interseccion_4_operadores_pct':round(min(100,max(0,q)),6),'sin_interseccion_con_capas_pct':round(max(0,100-p),6),'estado':'geometria_original_preliminar'})
 if len(rows)%50==0:print('UNION',len(rows),flush=True)
rows.append({'codigo_comuna':'12202','periodo_nominal':'2025-06','tecnologia':'5G','superficie_comunal_km2':None,'union_4_operadores_pct':None,'interseccion_4_operadores_pct':None,'sin_interseccion_con_capas_pct':None,'estado':'sin_geometria'})
out=D/'union_5g_original_comunal.csv'
with out.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
m={'sources':sources,'boundary_sha256':boundary_hash,'projection':'EPSG:6933','rows':346,'csv_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'method':'Actual union and intersection of four original-response polygons clipped to common communal boundaries. Individual areas cross-checked against prior published matrix. Not commercial or population coverage; missing intersection is not lack of service. Scope and date of layers not independently certified.'}
(D/'union_5g_original_comunal.metadata.json').write_bytes((json.dumps(m,indent=2)+'\n').encode('utf8'))
print('DONE',len(rows),'union mean',sum(r['union_4_operadores_pct'] or 0 for r in rows)/345,'intersection mean',sum(r['interseccion_4_operadores_pct'] or 0 for r in rows)/345,flush=True)
