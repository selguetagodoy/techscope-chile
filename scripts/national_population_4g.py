"""National 4G census estimates, using original Claro and source-quantized PBF.
One operator at a time; local communal clips for subsequent exact union.
No published raw geometries, no imputation."""
from pathlib import Path
import csv,json,hashlib,gc,sys
import numpy as np,shapely
from shapely import STRtree,union_all
from census_sensitivity import get_census
from original_coverage_pilot import layer as read_layer
import decode_pbf_coverage_fast as pbf
D=Path(__file__).parent
OUT=D/'national_population_4g';OUT.mkdir(exist_ok=True)
CLIPS=D/'union_4g_cache';CLIPS.mkdir(exist_ok=True)
OPS=['Claro','Entel','Movistar','Wom']
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:control={r['codigo_comuna']:r for r in csv.DictReader(f)}
def sha(b):return hashlib.sha256(b).hexdigest()
def atomic(p,b):
 t=p.with_suffix(p.suffix+'.tmp');t.write_bytes(b);t.replace(p)
def dump(p,v):atomic(p,(json.dumps(v,indent=2,default=lambda x:x.item())+'\n').encode())
def estimate(g,p,v,cover):
 shapely.prepare(cover)
 full=shapely.covers(cover,g);hit=shapely.intersects(cover,g);partial=hit&~full
 frac=np.zeros(len(g));frac[full]=1
 if partial.any():frac[partial]=shapely.area(shapely.intersection(g[partial],cover))/shapely.area(g[partial])
 assert np.nanmin(frac)>=-1e-8 and np.nanmax(frac)<=1+1e-8
 frac=np.clip(frac,0,1);pt=shapely.covers(cover,shapely.point_on_surface(g))
 result={}
 for label,w in [('poblacion',p),('viviendas_particulares',v)]:
  for k,x in [('estimacion_area_pct',frac),('punto_interior_pct',pt),('escenario_inferior_pct',frac>=1-1e-8),('escenario_superior_pct',frac>0)]:
   result[label+'_'+k]=round(float(100*np.dot(w,x)/w.sum()),6) if w.sum()>0 else None
  if w.sum():assert result[label+'_escenario_inferior_pct']<=result[label+'_estimacion_area_pct']+1e-6 and result[label+'_estimacion_area_pct']<=result[label+'_escenario_superior_pct']+1e-6
 return result
def census(c):
 g,p,v=get_census(c);x=control[c]
 assert len(g)==int(x['unidades_tabuladas']) and p.sum()==int(x['poblacion_tabulada']) and v.sum()==int(x['viviendas_tabuladas'])
 return g,p,v
def run(op):
 dest=OUT/op;dest.mkdir(exist_ok=True)
 raw=D/(f'{op}_4G_jun25_RNC.geojson' if op=='Claro' else f'{op}_4G_native_response.pbf')
 h=sha(raw.read_bytes())
 clipdir=CLIPS/(op+'_'+h[:12]+'_'+pbf.boundary_sha[:12]);clipdir.mkdir(exist_ok=True)
 meta={'operador':op,'source_sha256':h,'boundary_sha256':pbf.boundary_sha,'method':'vector_original_sin_simplificacion_solicitada' if op=='Claro' else 'vector_pbf_cuantizado','clip_dir':clipdir.name}
 pending=[c for c in pbf.comm if not (dest/(c+'.json')).exists() or not (clipdir/(c+'.wkb')).exists()]
 if not pending:return
 if op=='Claro':
  poly,tree,h2=read_layer(raw);assert h==h2
  ref={r['codigo_comuna']:r['cobertura_territorial_pct'] for r in json.loads((D/'census_original_coverage/Claro_4G_territory.json').read_bytes())['rows']}
 else:
  q=D/'pbf_coverage_fast'/f'{op}_4G_pbf_comunal.csv';m=json.loads(q.with_suffix('.metadata.json').read_bytes())
  assert m['pbf_sha256']==h and m['source_area_relative_error']<.0001 and sha(q.read_bytes())==m['csv_sha256']
  poly,m2=pbf.read_pbf(raw);assert m2['pbf_sha256']==h and m2['source_area_relative_error']<.0001
  tree=STRtree(poly)
  with q.open(encoding='utf8') as f:ref={r['codigo_comuna']:r['cobertura_territorial_pct'] for r in csv.DictReader(f)}
 dump(dest/'source.metadata.json',meta)
 for i,c in enumerate(sorted(pending,key=lambda c:int(control[c]['unidades_tabuladas']))):
  g=pbf.comm[c];path=clipdir/(c+'.wkb')
  if path.exists():cover=shapely.from_wkb(path.read_bytes())
  else:
   ids=tree.query(g,predicate='intersects');cover=union_all(shapely.intersection(poly[ids],g)) if len(ids) else shapely.GeometryCollection()
   assert cover.is_valid
   atomic(path,shapely.to_wkb(cover))
  pct=100*cover.area/g.area
  assert abs(pct-float(ref[c]))<.0001,(op,c,pct,ref[c])
  a,p,v=census(c)
  row={'codigo_comuna':c,'operador':op,'tecnologia':'4G','periodo_nominal':'2025-06','unidades_tabuladas':len(a),'poblacion_tabulada':int(p.sum()),'viviendas_particulares_tabuladas':int(v.sum()),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine']),'source_sha256':h,'metodo_geometria':meta['method'],**estimate(a,p,v,cover)}
  dump(dest/(c+'.json'),row)
  if (i+1)%25==0 or i==0:print('POP_4G',op,i+1,len(pending),flush=True)
  del a,p,v,cover
 del poly,tree;gc.collect()
 print('COMPLETE_OPERATOR',op,len(list(dest.glob('[0-9]*.json'))),flush=True)
def run_union():
 dest=OUT/'Union';dest.mkdir(exist_ok=True)
 metadata={op:json.loads((OUT/op/'source.metadata.json').read_bytes()) for op in OPS}
 for c in sorted(pbf.comm):
  if (dest/(c+'.json')).exists():continue
  a=[shapely.from_wkb((CLIPS/metadata[o]['clip_dir']/(c+'.wkb')).read_bytes()) for o in OPS]
  u=union_all(a);inter=a[0]
  for x in a[1:]:inter=inter.intersection(x)
  g=pbf.comm[c];pcts=[100*x.area/g.area for x in a];up=100*u.area/g.area
  assert max(pcts)-1e-6<=up<=min(100,sum(pcts))+1e-6
  gg,p,v=census(c);r=estimate(gg,p,v,u)
  for label in ('poblacion','viviendas_particulares'):
   k=label+'_estimacion_area_pct';values=[json.loads((OUT/o/(c+'.json')).read_bytes())[k] for o in OPS]
   if r[k] is not None:assert max(values)-1e-5<=r[k]<=min(100,sum(values))+1e-5
  dump(dest/(c+'.json'),{'codigo_comuna':c,'tecnologia':'4G','periodo_nominal':'2025-06','unidades_tabuladas':len(gg),'poblacion_tabulada':int(p.sum()),'viviendas_particulares_tabuladas':int(v.sum()),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine']),'union_territorial_pct':round(up,6),'interseccion_territorial_pct':round(100*inter.area/g.area,6),'metodo_geometria':'union_vector_original_y_pbf_cuantizado',**r})
  if len(list(dest.glob('*.json')))%25==0:print('UNION_4G',len(list(dest.glob('*.json'))),flush=True)
 print('COMPLETE_UNION',len(list(dest.glob('*.json'))),flush=True)
if __name__=='__main__':
 for op in (sys.argv[1:] or OPS):
  if op=='Union':run_union()
  else:run(op)
 if not sys.argv[1:]:run_union()
