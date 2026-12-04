from pathlib import Path
import csv,json,hashlib,collections
D=Path(__file__).parent;R=D/'techscope-census-research';out=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
universe={x['codigo_comuna']:x for x in read(R/'data/rnc/universo_comunal.csv')}
assert len(universe)==346
src=out/'estaciones_long_2024_2025.csv';a=read(src)
reg=collections.defaultdict(int);national=collections.defaultdict(int);com=collections.defaultdict(int)
for x in a:
 c=x['codigo_comuna'];n=int(x['registros']);p=x['periodo'];i=x['inventario'];o=x['empresa_original'];t=x['tecnologia']
 reg[(p,i,c[:2],universe[c]['region'],o,t)]+=n
 national[(p,i,o,t)]+=n
 com[(p,i,c,t)]+=n
for k,v in [('region_empresa_tecnologia',reg),('nacional_empresa_tecnologia',national),('comuna_tecnologia',com)]:
 cols={'region_empresa_tecnologia':['periodo','inventario','codigo_region','region','empresa_original','tecnologia'],'nacional_empresa_tecnologia':['periodo','inventario','empresa_original','tecnologia'],'comuna_tecnologia':['periodo','inventario','codigo_comuna','tecnologia']}[k]
 rows=[{**dict(zip(cols,key)),'registros':n} for key,n in sorted(v.items())]
 assert sum(r['registros'] for r in rows if r['inventario']=='STI')==50906
 assert sum(r['registros'] for r in rows if r['inventario']=='CRM')==58131
 write(out/f'estaciones_{k}_2024_2025.csv',rows)
 print('AGGREGATE',k,len(rows),flush=True)
# Use source-reported records per technology, divide by official population, no site equivalence.
census={x['codigo_comuna']:x for x in read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')}
dens=[]
for key,n in sorted(com.items()):
 p,i,c,t=key;pop=int(float(census[c]['poblacion_oficial_ine']))
 dens.append({'periodo':p,'inventario':i,'codigo_comuna':c,'tecnologia':t,'registros':n,'poblacion_ine_2024':pop,'registros_por_10000_habitantes':round(10000*n/pop,6) if pop else None})
write(out/'estaciones_tasa_registros_comunal.csv',dens)
(out/'estaciones_agregados.metadata.json').write_bytes((json.dumps({'source':'estaciones_long_2024_2025.csv','source_sha256':sha(src),'denominator':'INE Censo 2024 official population','notes':'Counts preserve reported records, not unique sites or active stations. The two inventories are not homologated. Rates are descriptive, not availability or coverage. Unreported combinations omitted, not zero-imputed.'},indent=2)+'\n').encode('utf8'))
print('DENSITIES',len(dens),flush=True)
