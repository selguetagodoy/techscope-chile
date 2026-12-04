"""Compute national operator-specific 5G census estimates from verified local clips."""
from pathlib import Path
import csv,json,hashlib,time,gc
import numpy as np,shapely
from census_sensitivity import get_census
D=Path(__file__).parent
out=D/'national_population_by_operator';out.mkdir(exist_ok=True)
m=json.loads((D/'union_5g_original_comunal.metadata.json').read_bytes())
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:control={r['codigo_comuna']:r for r in csv.DictReader(f)}
OPS=('Claro','Entel','Movistar','Wom')
def calculate(g,p,v,cover):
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
  if w.sum():assert result[label+'_escenario_inferior_pct']<=result[label+'_estimacion_area_pct']+1e-6<=result[label+'_escenario_superior_pct']+1e-6
 return result
codes=[c for c in control if control[c]['unidades_tabuladas']]
codes.sort(key=lambda c:int(control[c]['unidades_tabuladas']))
for i,c in enumerate(codes):
 dest=out/(c+'.json')
 if dest.exists():continue
 try:
  g,p,v=get_census(c)
  assert len(g)==int(control[c]['unidades_tabuladas']) and p.sum()==int(control[c]['poblacion_tabulada']) and v.sum()==int(control[c]['viviendas_tabuladas'])
  union=json.loads((D/'national_population_union'/(c+'.json')).read_bytes())
  rows=[]
  for op in OPS:
   sha=m['sources'][op]['sha256'];path=D/'union_5g_cache'/f'{op}_{sha[:12]}_{m["boundary_sha256"][:12]}'/(c+'.wkb')
   cover=shapely.from_wkb(path.read_bytes());r=calculate(g,p,v,cover)
   for label in ('poblacion','viviendas_particulares'):
    key=label+'_estimacion_area_pct'
    if r[key] is not None:assert r[key]<=float(union[key])+1e-5,(c,op,key)
   rows.append({'codigo_comuna':c,'operador':op,'tecnologia':'5G','periodo_nominal':'2025-06','unidades_tabuladas':len(g),'poblacion_tabulada':int(p.sum()),'viviendas_particulares_tabuladas':int(v.sum()),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine']),'source_sha256':sha,**r})
   del cover
  for label in ('poblacion','viviendas_particulares'):
   k=label+'_estimacion_area_pct';a=[r[k] for r in rows]
   if all(x is not None for x in a):assert float(union[k])<=min(100,sum(a))+1e-5
  tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(rows,indent=2),encoding='utf8');tmp.replace(dest)
  if (i+1)%25==0 or i==0:print('DONE_COMMUNES',i+1,c,flush=True)
  del g,p,v,rows
  if (i+1)%10==0:gc.collect()
 except Exception as e:print('FAIL',c,type(e).__name__,str(e)[:200],flush=True)
print('COMPLETE',len(list(out.glob('*.json'))),flush=True)
