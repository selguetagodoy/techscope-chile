from pathlib import Path
import json,hashlib,csv,time
import numpy as np
import shapely
from shapely.geometry import shape
from shapely import STRtree,union_all
from pyproj import Transformer
D=Path(__file__).parent
T=Transformer.from_crs(4326,6933,always_xy=True).transform
def flatten(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for p in g.geoms:yield from flatten(p)
def project(g):
 a=shapely.transform(np.array(list(flatten(g)),dtype=object),T,interleaved=False)
 bad=~shapely.is_valid(a)
 if bad.any():a=np.concatenate((a[~bad],np.array([p for x in shapely.make_valid(a[bad]) for p in flatten(x)],dtype=object)))
 return a[~shapely.is_empty(a)]
paths=sorted((D/'historical_wom_5g_2023').glob('batch_*.geojson'))
assert len(paths)==10
seen=set();all_poly=[];sources=[]
for path in paths:
 raw=path.read_bytes();j=json.loads(raw)
 for f in j['features']:
  oid=f['properties']['objectid'];assert oid not in seen;seen.add(oid)
  all_poly.extend(project(shape(f['geometry'])))
 sources.append({'file':path.name,'sha256':hashlib.sha256(raw).hexdigest(),'records':len(j['features'])})
assert len(seen)==29
polys=np.array(all_poly,dtype=object);tree=STRtree(polys)
print('LOADED',len(seen),len(polys),flush=True)
gfile=D/'chile_communes.geojson';raw=gfile.read_bytes();j=json.loads(raw)
rows=[]
for f in j['features']:
 c=str(f['properties']['commune_code']).zfill(5);g=union_all(project(shape(f['geometry'])))
 assert g.area>0
 ids=tree.query(g,predicate='intersects')
 area=union_all(shapely.intersection(polys[ids],g)).area if len(ids) else 0
 pct=area/g.area*100;assert -1e-8<=pct<=100+1e-6
 rows.append({'codigo_comuna':c,'operador':'Wom','tecnologia':'5G','periodo_nominal':'2023-12','superficie_comunal_km2':round(g.area/1e6,6),'superficie_cubierta_km2':round(area/1e6,6),'cobertura_territorial_pct':round(min(100,max(0,pct)),6)})
 if len(rows)%50==0:print('COMPUTED',len(rows),flush=True)
assert len(rows)==345 and len({r['codigo_comuna'] for r in rows})==345
rows.append({'codigo_comuna':'12202','operador':'Wom','tecnologia':'5G','periodo_nominal':'2023-12','superficie_comunal_km2':None,'superficie_cubierta_km2':None,'cobertura_territorial_pct':None})
p=D/'wom_5g_dic2023_territorial.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(sorted(rows,key=lambda x:x['codigo_comuna']))
meta={'source':'https://licancabur.subtel.gob.cl/server/rest/services/Coberturas_dic_2023/MapServer/44','source_count':29,'period_nominal':'2023-12','boundary_sha256':hashlib.sha256(raw).hexdigest(),'crs':'EPSG:6933','source_batches':sources,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'limitations':'Historical public layer, scope and completeness versus 2025 not verified; no requested simplification. Batch hashes refer to locally serialized GeoJSON, not raw HTTP bytes. Not commercial or population coverage.'}
(D/'wom_5g_dic2023_territorial.metadata.json').write_bytes((json.dumps(meta,indent=2)+'\n').encode('utf8'))
print('DONE',len(rows),'POSITIVE',sum((r['cobertura_territorial_pct'] or 0)>0 for r in rows),'MEAN',sum(r['cobertura_territorial_pct'] or 0 for r in rows)/345,flush=True)
