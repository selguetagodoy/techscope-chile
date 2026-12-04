"""Source-aware regional summaries and cross-technology coverage inventory.
No commercial inference, no pooling of coverage percentages across communes."""
from pathlib import Path
import csv,json,hashlib,collections,math
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,a):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
u={r['codigo_comuna']:r for r in read(R/'data/rnc/universo_comunal.csv')};assert len(u)==346
current=read(W/'cobertura_actual_4g_5g_matriz_completa.csv')
# The common geometry area is derived from the original 5G reference, not political area stats.
ref=read(R/'data/rnc/rnc-original/cobertura_5g_geometria_original.csv')
area={r['codigo_comuna']:float(r['superficie_comunal_km2']) for r in ref if r['operador']=='Claro' and r['superficie_comunal_km2']}
assert len(area)==345
g=collections.defaultdict(list)
for r in current:
 c=r['codigo_comuna'];g[(r['operador'],r['tecnologia'],c[:2])].append(r);g[(r['operador'],r['tecnologia'],'CL')].append(r)
summary=[]
for (op,t,reg),a in sorted(g.items()):
 b=[r for r in a if r['superficie_cubierta_pct']!='']
 n=len(b);den=sum(area[r['codigo_comuna']] for r in b)
 assert all(0<=float(r['superficie_cubierta_pct'])<=100 for r in b)
 cnt=collections.Counter(r['metodo'] for r in b)
 summary.append({'operador':op,'tecnologia':t,'periodo_nominal':'2025-06','codigo_region':reg,'region':'Chile' if reg=='CL' else a[0]['region'],'comunas_universo':len(a),'comunas_con_valor':n,'comunas_vector_original':cnt['vector_original_sin_simplificacion_solicitada'],'comunas_vector_pbf':cnt['vector_pbf_cuantizado'],'comunas_estimacion_raster':cnt['estimacion_raster_export_map'],'comunas_interseccion_positiva':sum(float(r['superficie_cubierta_pct'])>0 for r in b),'comunas_superficie_ge50':sum(float(r['superficie_cubierta_pct'])>=50 for r in b),'superficie_comunal_analizada_km2':round(den,6),'superficie_cubierta_pct_ponderada_area':round(sum(area[r['codigo_comuna']]*float(r['superficie_cubierta_pct']) for r in b)/den,6) if den else None,'promedio_simple_comunal_pct':round(sum(float(r['superficie_cubierta_pct']) for r in b)/n,6) if n else None})
assert len(summary)==136
p=W/'cobertura_actual_4g_5g_agregados_regionales.csv';write(p,summary)
dump(p.with_suffix('.metadata.json'),{'rows':len(summary),'source':'cobertura_actual_4g_5g_matriz_completa.csv','source_sha256':sha(W/'cobertura_actual_4g_5g_matriz_completa.csv'),'csv_sha256':sha(p),'method':'Area-weighted percentages using common projected commune geometry area; simple mean separately. Only nonnull rows. Method counts per group, no merging operators or technologies, not population or service coverage.'})
# Pair current 4G and 5G per commune and operator, without assuming subset relationship.
idx={(r['codigo_comuna'],r['operador'],r['tecnologia']):r for r in current}
pairs=[]
for c in sorted(u):
 for op in ('Claro','Entel','Movistar','Wom'):
  a=idx[c,op,'4G'];b=idx[c,op,'5G']
  x=float(a['superficie_cubierta_pct']) if a['superficie_cubierta_pct']!='' else None;y=float(b['superficie_cubierta_pct']) if b['superficie_cubierta_pct']!='' else None
  pairs.append({'codigo_comuna':c,'operador':op,'periodo_nominal':'2025-06','superficie_4g_pct':x,'superficie_5g_pct':y,'diferencia_4g_menos_5g_pp':round(x-y,6) if x is not None and y is not None else None,'metodo_4g':a['metodo'],'metodo_5g':b['metodo'],'estado_4g':a['estado'],'estado_5g':b['estado']})
assert len(pairs)==1384
p=W/'cobertura_actual_comparacion_4g_5g_comunal.csv';write(p,pairs)
dump(p.with_suffix('.metadata.json'),{'rows':len(pairs),'source_sha256':sha(W/'cobertura_actual_4g_5g_matriz_completa.csv'),'csv_sha256':sha(p),'notes':'Difference of area percentages, not actual geographic set subtraction or technological transition. Source layers may differ in scope and date.'})
# Source-specific historic rows, preserving exact service/layer and raw published names.
registry=read(W/'registro_estado_capas_historicas.csv');meta_by_file={}
for p in W.glob('*.metadata.json'):
 try:m=json.loads(p.read_bytes())
 except (ValueError,OSError):continue
 if m.get('source') and isinstance(m['source'],str) and m.get('csv_sha256'):meta_by_file[p.name.replace('.metadata.json','.csv')]=m
history=[]
for p in W.glob('*.csv'):
 m=meta_by_file.get(p.name)
 if not m:continue
 match=next((r for r in registry if r['url']==m['source'] and r['estado']=='matriz_comunal_original_validada'),None)
 if not match:continue
 a=read(p)
 if len(a)!=346 or 'cobertura_territorial_pct' not in a[0]:continue
 assert len({r['codigo_comuna'] for r in a})==346 and sha(p)==m['csv_sha256']
 for r in a:history.append({'codigo_comuna':r['codigo_comuna'],'servicio':match['servicio'],'capa':match['capa'],'nombre_capa_original':match['nombre'],'periodo_catalogo':match['periodo_nominal'],'fuente':match['url'],'superficie_cubierta_pct':r['cobertura_territorial_pct'],'metodo':'geometria_original_sin_simplificacion_solicitada','archivo_origen':p.name})
# WOM 2023 already lives in the previously deployed source directory.
p0=R/'data/rnc/rnc-length-history/wom_5g_dic2023_territorial.csv';m=json.loads(p0.with_suffix('.metadata.json').read_bytes());match=next(r for r in registry if r['url']==m['source'])
if not any(r['fuente']==m['source'] for r in history):
 assert sha(p0)==m['csv_sha256']
 for r in read(p0):history.append({'codigo_comuna':r['codigo_comuna'],'servicio':match['servicio'],'capa':match['capa'],'nombre_capa_original':match['nombre'],'periodo_catalogo':match['periodo_nominal'],'fuente':match['url'],'superficie_cubierta_pct':r['cobertura_territorial_pct'],'metodo':'geometria_original_sin_simplificacion_solicitada','archivo_origen':p0.relative_to(R).as_posix()})
keys={(r['codigo_comuna'],r['servicio'],r['capa']) for r in history}
assert len(history)==len(keys) and len(history)%346==0
history.sort(key=lambda r:(r['periodo_catalogo'],r['servicio'],int(r['capa']),r['codigo_comuna']))
p=W/'cobertura_historica_original_por_capa.csv';write(p,history)
dump(p.with_suffix('.metadata.json'),{'rows':len(history),'layers':len(history)//346,'csv_sha256':sha(p),'notes':'Unique source key service/layer/CUT; do not sum frequencies, thresholds or layers. Historical scope and periods not harmonized.'})
# Refresh warehouse manifest preserving metadata of previously versioned objects.
p=W/'manifest.json';m=json.loads(p.read_bytes());old={r['file']:r for r in m['datasets']};items=[]
for f in sorted(W.iterdir()):
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 x={**old.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':x['rows']=len(read(f))
 items.append(x)
m['datasets']=items;dump(p,m)
print('REGIONAL',len(summary),'PAIR',len(pairs),'HISTORICAL_SOURCE_ROWS',len(history),'FILES',len(items),'CSV_ROWS',sum(x.get('rows',0) for x in items),flush=True)
print('NATIONAL',json.dumps([r for r in summary if r['codigo_region']=='CL']),flush=True)
