"""Incremental national union-5G census estimates. Public INE aggregates, no microdata publication."""
from pathlib import Path
import csv,json,hashlib,concurrent.futures,time,math
import numpy as np
import shapely
from shapely import union_all
from multioperator_census_pilot import census
from census_sensitivity import get_census
D=Path(__file__).parent
out=D/'national_population_union';out.mkdir(exist_ok=True)
m=json.loads((D/'union_5g_original_comunal.metadata.json').read_bytes())
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:control={r['codigo_comuna']:r for r in csv.DictReader(f)}
OPS=('Claro','Entel','Movistar','Wom')
def process(c):
 try:
  dest=out/(c+'.json')
  if dest.exists():return c,'cached'
  # Existing census() validates exact OBJECTID universe and keeps local cache only.
  rows=census(c)
  assert len(rows)==int(control[c]['unidades_tabuladas'])
  g=np.array([r[0] for r in rows],dtype=object);p=np.array([r[1] or 0 for r in rows]);v=np.array([r[2] or 0 for r in rows])
  assert p.sum()==int(control[c]['poblacion_tabulada']) and v.sum()==int(control[c]['viviendas_tabuladas'])
  geoms=[shapely.from_wkb((D/'union_5g_cache'/f'{o}_{m["sources"][o]["sha256"][:12]}_{m["boundary_sha256"][:12]}'/(c+'.wkb')).read_bytes()) for o in OPS]
  u=union_all(geoms);shapely.prepare(u)
  full=shapely.covers(u,g);hit=shapely.intersects(u,g);partial=hit&~full
  frac=np.zeros(len(g));frac[full]=1
  if partial.any():frac[partial]=shapely.area(shapely.intersection(g[partial],u))/shapely.area(g[partial])
  assert np.nanmin(frac)>=-1e-8 and np.nanmax(frac)<=1+1e-8
  frac=np.clip(frac,0,1);pt=shapely.covers(u,shapely.point_on_surface(g))
  row={'codigo_comuna':c,'periodo_nominal':'2025-06','tecnologia':'5G','unidades_tabuladas':len(g),'poblacion_tabulada':int(p.sum()),'viviendas_particulares_tabuladas':int(v.sum()),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine'])}
  for label,w in [('poblacion',p),('viviendas_particulares',v)]:
   for k,x in [('estimacion_area_pct',frac),('punto_interior_pct',pt),('escenario_inferior_pct',frac>=1-1e-8),('escenario_superior_pct',frac>0)]:
    row[label+'_'+k]=round(float(100*np.dot(w,x)/w.sum()),6) if w.sum()>0 else None
   if w.sum()>0:assert row[label+'_escenario_inferior_pct']<=row[label+'_estimacion_area_pct']+1e-6<=row[label+'_escenario_superior_pct']+1e-6
  tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(row,indent=2),encoding='utf8');tmp.replace(dest)
  return c,row['poblacion_estimacion_area_pct']
 except Exception as e:return c,'FAILED '+type(e).__name__+': '+str(e)[:180]
# Import previously validated pilot, identical union method.
pilot=D/'piloto_union_5g_poblacion.csv'
with pilot.open(encoding='utf8') as f:
 for r in csv.DictReader(f):
  c=r['codigo_comuna'];dest=out/(c+'.json')
  for k,v in r.items():
   if k not in ('codigo_comuna','periodo_nominal','tecnologia'):r[k]=float(v) if v else None
  if not dest.exists():dest.write_text(json.dumps(r,indent=2),encoding='utf8')
pending=[c for c in control if control[c]['unidades_tabuladas'] and not (out/(c+'.json')).exists()]
# Balanced acquisition: small and high-population communes alternated.
small=sorted(pending,key=lambda c:int(control[c]['unidades_tabuladas']))
large=sorted(pending,key=lambda c:-int(control[c]['poblacion_tabulada']))
selected=[]
for a,b in zip(small,large):
 for c in (a,b):
  if c not in selected:selected.append(c)
import sys
limit=int(sys.argv[1]) if len(sys.argv)>1 else 24
# Sequential public queries: reuse existing requests session and avoid concurrent overload.
for c in selected[:limit]:
 print('RESULT',*process(c),flush=True)
print('COMPLETE',len(list(out.glob('*.json'))),flush=True)
