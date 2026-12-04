"""Aggregate population in the 24 cached pilot communes using actual unions, not sums."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
import shapely
from shapely import union_all
from census_sensitivity import get_census
D=Path(__file__).parent
CODES=['15101','01101','02101','03101','04101','05101','13101','06101','07101','16101','08101','09101','14101','10101','11101','12101','01403','01405','05201','02203','15201','08314','13203','11303']
OPS=('Claro','Entel','Movistar','Wom')
m=json.loads((D/'union_5g_original_comunal.metadata.json').read_bytes())
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:control={r['codigo_comuna']:r for r in csv.DictReader(f)}
rows=[]
for c in CODES:
 g,p,v=get_census(c)
 assert len(g)==int(control[c]['unidades_tabuladas']) and p.sum()==int(control[c]['poblacion_tabulada']) and v.sum()==int(control[c]['viviendas_tabuladas'])
 geoms=[shapely.from_wkb((D/'union_5g_cache'/f'{o}_{m["sources"][o]["sha256"][:12]}_{m["boundary_sha256"][:12]}'/(c+'.wkb')).read_bytes()) for o in OPS]
 u=union_all(geoms);shapely.prepare(u)
 full=shapely.covers(u,g);hit=shapely.intersects(u,g);partial=hit&~full
 frac=np.zeros(len(g));frac[full]=1
 if partial.any():frac[partial]=shapely.area(shapely.intersection(g[partial],u))/shapely.area(g[partial])
 assert np.nanmin(frac)>=-1e-8 and np.nanmax(frac)<=1+1e-8
 frac=np.clip(frac,0,1);pt=shapely.covers(u,shapely.point_on_surface(g))
 def pct(w,val):return round(float(100*np.dot(w,val)/w.sum()),6) if w.sum()>0 else None
 row={'codigo_comuna':c,'periodo_nominal':'2025-06','tecnologia':'5G','unidades_tabuladas':len(g),'poblacion_tabulada':int(p.sum()),'viviendas_particulares_tabuladas':int(v.sum()),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine'])}
 for label,w in [('poblacion',p),('viviendas_particulares',v)]:
  for k,x in [('estimacion_area_pct',frac),('punto_interior_pct',pt),('escenario_inferior_pct',frac>=1-1e-8),('escenario_superior_pct',frac>0)]:
   row[label+'_'+k]=pct(w,x)
 rows.append(row);print('PILOT_UNION',c,row['poblacion_estimacion_area_pct'],flush=True)
p=D/'piloto_union_5g_poblacion.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
(D/'piloto_union_5g_poblacion.metadata.json').write_bytes((json.dumps({'sources':m['sources'],'boundary_sha256':m['boundary_sha256'],'rows':24,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'method':'Original-response polygons clipped to commune, union of four operators, area-proportional allocation inside tabulated census units; scenarios not statistical intervals. Nonrandom sample, not national coverage. Census geometries partly outside commune boundaries can introduce differences. No inference for unrepresented residents.'},indent=2)+'\n').encode('utf8'))
