from pathlib import Path
import csv,json,hashlib,collections,shutil
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
# Every response is independently classified. Never publish raw PBF.
data=[];audit=[]
for p in sorted((D/'pbf_coverage_communal').glob('*.csv')):
 md=p.with_suffix('.metadata.json')
 if not md.exists():continue
 m=json.loads(md.read_bytes());a=read(p);assert len(a)==346 and len({r['codigo_comuna'] for r in a})==346 and sha(p)==m['csv_sha256']
 op=a[0]['operador'];tech=a[0]['tecnologia']
 raw=D/f'{op}_{tech}_native_response.pbf'
 assert sha(raw)==m['pbf_sha256']
 for r in a:
  assert r['cobertura_territorial_pct']=='' if r['codigo_comuna']=='12202' else 0<=float(r['cobertura_territorial_pct'])<=100
 audit.append({'operador':op,'tecnologia':tech,'estado':'vector_pbf_cuantizado_validado','respuesta_sha256':m['pbf_sha256'],'cuantizacion_x_m':m['scale_m'][0],'cuantizacion_y_m':m['scale_m'][1],'vertices':m['vertices'],'anillos':m['rings'],'control_error_pp':m.get('control_max_error_pp'),'fuente':m['source']})
 for f in (p,md):shutil.copyfile(f,W/f.name)
 if op!='Claro':data.extend(a)
if audit:write(W/'auditoria_recuperacion_pbf.csv',audit)
if data:
 assert len({(r['codigo_comuna'],r['operador'],r['tecnologia']) for r in data})==len(data)
 p=W/'cobertura_4g_vector_pbf_avance.csv';write(p,data)
 dump(p.with_suffix('.metadata.json'),{'rows':len(data),'source_control':'Claro_5G_pbf_comunal.metadata.json','control_max_error_pp':next(r['control_error_pp'] for r in audit if r['operador']=='Claro'),'csv_sha256':sha(p),'limitations':'Vector geometries decoded from public quantized PBF response, not identical original GeoJSON representations. Preserve separate method flags; control is a different layer.'})
# Compute distinct completeness of vector and raster sources.
current=W/'cobertura_actual_4g_5g_matriz_completa.csv';a=read(current)
pbf={(r['codigo_comuna'],r['operador'].lower(),r['tecnologia']):r for r in data if r['cobertura_territorial_pct']!=''}
original=sum(r['metodo'].startswith('vector_original') for r in a)
for r in a:
 k=(r['codigo_comuna'],r['operador'].lower(),r['tecnologia'])
 if k in pbf:
  b=pbf[k]
  # Preserve estimates in separate table and promote direct source vector with explicit quantization.
  r['superficie_cubierta_pct']=b['cobertura_territorial_pct'];r['metodo']='vector_pbf_cuantizado';r['estado']='vector_pbf_cuantizado_validado';r['fuente']=f"data/rnc/research-warehouse/{b['operador']}_{b['tecnologia']}_pbf_comunal.csv"
  for f in ('pixel_m','error_area_mascara_pct','error_control_claro_5g_pp','error_control_adicional_pp','sha256_imagen_raster'):r[f]=None
write(current,a)
counts=collections.Counter(r['estado'] for r in a)
dump(current.with_suffix('.metadata.json'),{'rows':len(a),'status_counts':dict(counts),'csv_sha256':sha(current),'notes':'Separate vector original, quantized vector, raster estimates and null. No commercial coverage. Raster source table retained separately even where quantized geometry now exists.'})
p=W/'auditoria_completitud_rnc.csv';q=read(p)
remove={'Disponibilidad matriz 4G/5G original o estimada','Disponibilidad matriz 4G/5G con control positivo','Geometría vectorial 4G/5G original o cuantizada','Geometría vectorial PBF 4G'}
q=[r for r in q if r['familia'] not in remove]
def add(f,t,d,n):q.append({'familia':f,'universo_objetivo':t,'completado_validado':d,'unidad':'combinaciones comuna/operador/tecnologia','porcentaje':round(100*d/t,6),'criterio':n})
quant=len(pbf);raster=sum(r['metodo']=='estimacion_raster_export_map' for r in a);positive=sum(r['estado']=='estimacion_control_positivo' for r in a)
add('Geometría vectorial PBF 4G',1035,quant,'Recuperación vectorial con cuantización explícita, validación topológica y control contra Claro 5G; no GeoJSON exacto.')
add('Geometría vectorial 4G/5G original o cuantizada',2760,original+quant,'No incluye estimaciones raster.')
add('Disponibilidad matriz 4G/5G original o estimada',2760,original+quant+raster,'Separación estricta de métodos, faltantes explícitos.')
add('Disponibilidad matriz 4G/5G con control positivo',2760,original+quant+positive,'Originales, PBF cuantizado validado o estimaciones con control positivo; diferentes niveles de evidencia.')
write(p,q);m=json.loads(p.with_suffix('.metadata.json').read_bytes());m.update(rows=q,csv_sha256=sha(p));dump(p.with_suffix('.metadata.json'),m)
p=W/'manifest.json';m=json.loads(p.read_bytes());entries={r['file']:r for r in m['datasets']}
for f in W.iterdir():
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 e={**entries.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':e['rows']=len(read(f))
 entries[f.name]=e
m['datasets']=sorted(entries.values(),key=lambda r:r['file']);dump(p,m)
print('SNAPSHOT',json.dumps({'counts':dict(counts),'original':original,'pbf':quant,'raster':raster,'positive':positive,'files':len(entries),'csv_rows':sum(r.get('rows',0) for r in entries.values())}),flush=True)
