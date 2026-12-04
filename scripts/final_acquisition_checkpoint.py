from pathlib import Path
import csv,json,hashlib,collections
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=W/'cobertura_actual_4g_5g_matriz_completa.csv';a=read(p)
orig=sum(r['metodo'].startswith('vector') for r in a)
estimated=sum(r['metodo']=='estimacion_raster_export_map' for r in a)
positive=sum(r['estado']=='estimacion_control_positivo' for r in a)
assert len(a)==2768 and orig==1725
rows=[]
for path in sorted((D/'national_population_by_operator').glob('*.json')):
 j=json.loads(path.read_bytes());assert len(j)==4 and len({r['operador'] for r in j})==4
 rows.extend(j)
if rows:
 p=W/'poblacion_5g_operador_avance.csv';write(p,rows)
 assert len(rows)==len({(r['codigo_comuna'],r['operador']) for r in rows})
 dump(p.with_suffix('.metadata.json'),{'rows':len(rows),'communes':len(rows)//4,'target_communes':345,'csv_sha256':sha(p),'notes':'Estimates using original coverage clipped to each commune and disclosed census units. Same method as joint national union. No extrapolation from incomplete per-operator series.'})
audit=W/'auditoria_completitud_rnc.csv';q=read(audit)
q=[r for r in q if r['familia'] not in ('Disponibilidad matriz 4G/5G original o estimada','Estimaciones raster 4G con control de referencia')]
def entry(f,t,d,n):return {'familia':f,'universo_objetivo':t,'completado_validado':d,'unidad':'combinaciones comuna/operador/tecnologia','porcentaje':round(100*d/t,6),'criterio':n}
q.extend([entry('Disponibilidad matriz 4G/5G original o estimada',2760,orig+estimated,'Disponibilidad estructural de valores, no todos con control positivo. Estimaciones no equivalen a vectores.'),entry('Disponibilidad matriz 4G/5G con control positivo',2760,orig+positive,'Originales o estimación con referencia positiva y controles disponibles; no validación independiente de capas faltantes.'),entry('Población 5G por operador',1380,len(rows),'Estimación censal en unidades tabuladas; cuatro operadores, 345 comunas.')])
write(audit,q);m=json.loads(audit.with_suffix('.metadata.json').read_bytes());m.update(rows=q,csv_sha256=sha(audit));dump(audit.with_suffix('.metadata.json'),m)
p=W/'manifest.json';m=json.loads(p.read_bytes());entries={r['file']:r for r in m['datasets']}
for f in W.iterdir():
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 e={**entries.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':e['rows']=len(read(f))
 entries[f.name]=e
m['datasets']=sorted(entries.values(),key=lambda r:r['file']);dump(p,m)
print('FINAL_CHECKPOINT',json.dumps({'orig':orig,'raster':estimated,'positive':positive,'operator_pop_rows':len(rows),'files':len(entries),'csv_rows':sum(r.get('rows',0) for r in entries.values())}),flush=True)
