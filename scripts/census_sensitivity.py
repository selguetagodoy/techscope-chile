from pathlib import Path
import json,hashlib,time,math
import numpy as np
import shapely
from shapely.geometry import shape,box
from shapely import make_valid,STRtree,union_all
from shapely.ops import transform
from pyproj import Transformer
D=Path(__file__).parent
T=Transformer.from_crs(4326,6933,always_xy=True).transform
def parts(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for x in g.geoms:yield from parts(x)
def valid(g):
 g=transform(T,g)
 return union_all(list(parts(g if g.is_valid else make_valid(g))))
def get_census(c):
 f=json.loads((D/'census_cache'/f'{c}.geojson').read_bytes())['features']
 geoms=[];pop=[];viv=[]
 for x in f:
  p=x['properties'];g=valid(shape(x['geometry']))
  assert g.area>0
  geoms.append(g);pop.append(p['n_per'] if p['n_per'] is not None and p['n_per']>=0 else 0);viv.append(p['n_vp'] if p['n_vp'] is not None and p['n_vp']>=0 else 0)
 return np.array(geoms,dtype=object),np.array(pop),np.array(viv)
def read_layer(p):
 raw=p.read_bytes();j=json.loads(raw);poly=[]
 for g in parts(shape(j['features'][0]['geometry'])):poly.extend(parts(valid(g)))
 return np.array(poly,dtype=object),STRtree(poly),hashlib.sha256(raw).hexdigest()
def calculate(geoms,pop,viv,poly,tree):
 bounds=shapely.total_bounds(geoms);clip=box(*bounds)
 ids=tree.query(clip,predicate='intersects')
 if not len(ids):return {'area_pop_pct':0.,'area_viv_pct':0.,'point_pop_pct':0.,'point_viv_pct':0.,'lower_pop_pct':0.,'upper_pop_pct':0.}
 cover=union_all(shapely.intersection(poly[ids],clip))
 if not cover.is_valid:cover=make_valid(cover)
 shapely.prepare(cover)
 full=shapely.covers(cover,geoms)
 hit=shapely.intersects(cover,geoms)
 partial=hit&~full
 frac=np.zeros(len(geoms));frac[full]=1
 if partial.any():frac[partial]=shapely.area(shapely.intersection(geoms[partial],cover))/shapely.area(geoms[partial])
 assert np.nanmin(frac)>=-1e-8 and np.nanmax(frac)<=1+1e-8
 frac=np.clip(frac,0,1);pt=shapely.covers(cover,shapely.point_on_surface(geoms))
 def pct(weights,val):return round(float(100*np.dot(weights,val)/weights.sum()),6) if weights.sum()>0 else None
 return {'area_pop_pct':pct(pop,frac),'area_viv_pct':pct(viv,frac),'point_pop_pct':pct(pop,pt),'point_viv_pct':pct(viv,pt),'lower_pop_pct':pct(pop,frac>=1-1e-8),'upper_pop_pct':pct(pop,frac>0)}
def main():
 codes=['13101','01403','08314','02101','08101','05101']
 cache={c:get_census(c) for c in codes}
 rows=[]
 for mode,name in [('original','Claro_5G_jun25_RNC.geojson'),('simplified','Claro_5G_jun25_RNC_simplified_001deg.geojson')]:
  poly,tree,sha=read_layer(D/name);print('LAYER',mode,len(poly),flush=True)
  for c,(geoms,pop,viv) in cache.items():
   start=time.monotonic();r={'codigo_comuna':c,'mode':mode,'source_sha256':sha,'pop':int(pop.sum()),'viv':int(viv.sum()),**calculate(geoms,pop,viv,poly,tree)}
   rows.append(r);print('RESULT',r,'seconds',round(time.monotonic()-start,2),flush=True)
  del poly,tree
 (D/'census_sensitivity.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
 print('DONE',len(rows),flush=True)
if __name__=='__main__':main()
