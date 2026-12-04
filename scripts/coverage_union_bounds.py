from pathlib import Path
import csv,json,hashlib,collections,math
D=Path(__file__).parent;R=D/'techscope-census-research'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,a):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a)
src=R/'data/rnc/rnc-original'
territory=collections.defaultdict(list)
for r in read(src/'cobertura_5g_geometria_original.csv'):territory[r['codigo_comuna']].append(r)
a=[]
for c,v in sorted(territory.items()):
 assert len(v)==4 and len({r['operador'] for r in v})==4
 p=[float(r['cobertura_territorial_pct']) for r in v if r['cobertura_territorial_pct']!='']
 assert len(p) in (0,4)
 a.append({'codigo_comuna':c,'tecnologia':'5G','periodo_nominal':'2025-06','operadores_con_dato':len(p),'limite_inferior_union_territorial_pct':max(p) if p else None,'limite_superior_union_territorial_pct':min(100,sum(p)) if p else None,'limite_inferior_interseccion_cuatro_pct':max(0,sum(p)-300) if p else None,'limite_superior_interseccion_cuatro_pct':min(p) if p else None})
assert len(a)==346 and sum(r['operadores_con_dato']==4 for r in a)==345
p=D/'cobertura_5g_limites_superposicion.csv';write(p,a)
meta={'source':'data/rnc/rnc-original/cobertura_5g_geometria_original.csv','source_sha256':hashlib.sha256((src/'cobertura_5g_geometria_original.csv').read_bytes()).hexdigest(),'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'method':'Frechet bounds on measure of union and intersection of four sets using individual area percentages. No overlap geometry calculation. Limits conditional on same valid commune boundaries and complete source geometries; not commercial or population coverage. Rounding of input up to six decimals.','rows':346,'valid':345}
(D/'cobertura_5g_limites_superposicion.metadata.json').write_bytes((json.dumps(meta,indent=2)+'\n').encode('utf8'))
print('BOUNDS',len(a),'positive_lower',sum((r['limite_inferior_union_territorial_pct'] or 0)>0 for r in a),'lower_mean',sum(r['limite_inferior_union_territorial_pct'] or 0 for r in a)/345,'upper_mean',sum(r['limite_superior_union_territorial_pct'] or 0 for r in a)/345)
