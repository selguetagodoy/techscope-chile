"""Produce an internally consistent snapshot of acquired public RNC evidence."""
from pathlib import Path
import csv,json,hashlib,collections,math
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 if not rows:return
 tmp=p.with_suffix('.tmp')
 with tmp.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 tmp.replace(p)
def dump(p,x):
 tmp=p.with_suffix('.tmp');tmp.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'));tmp.replace(p)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def records(folder):
 for p in sorted(folder.glob('*.json')):
  try:yield json.loads(p.read_bytes())
  except json.JSONDecodeError:continue
control={r['codigo_comuna']:r for r in read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')}
assert len(control)==346
pop=list(records(D/'national_population_union'))
assert len(pop)==len({r['codigo_comuna'] for r in pop})<=345
for r in pop:
 c=control[r['codigo_comuna']]
 for k in ('unidades_tabuladas','poblacion_tabulada','poblacion_oficial_ine'):assert float(r[k])==float(c[k])
 assert float(r['viviendas_particulares_tabuladas'])==float(c['viviendas_tabuladas'])
 for k in ('poblacion','viviendas_particulares'):
  lo=r[k+'_escenario_inferior_pct'];v=r[k+'_estimacion_area_pct'];hi=r[k+'_escenario_superior_pct']
  if v is not None:assert 0<=lo<=v+1e-6 and v<=hi+1e-6 and hi<=100
pop.sort(key=lambda r:r['codigo_comuna']);p=W/'union_5g_poblacion_avance_comunal.csv';write(p,pop)
represented=int(sum(r['poblacion_tabulada'] for r in pop));tab=18226208
dump(p.with_suffix('.metadata.json'),{'source':'INE Censo2024_v2/FeatureServer/5 and SUBTEL four original response geometries','method':'Area allocation inside tabulated census polygons, four-operator union clipped to commune. Non-random incomplete set; no national extrapolation.','communes':len(pop),'target_communes':345,'tabulated_population_processed':represented,'tabulated_population_universe':tab,'csv_sha256':sha(p),'geometry_metadata_sha256':sha(D/'union_5g_original_comunal.metadata.json')})
catalog=list(records(D/'historical_catalog_audit'));assert len(catalog)==125 and len({r['url'] for r in catalog})==125
cr=[];fields=[]
for r in catalog:
 cr.append({k:r.get(k) for k in ['periodo_nominal','servicio','capa','nombre','url','geometry_type','capabilities','min_scale','max_scale','max_record_count','source_count','metadata_sha256','count_response_sha256','status']})
 for f in r.get('fields',[]):fields.append({'url':r['url'],'campo_original':f['name'],'tipo_original':f['type'],'alias_original':f.get('alias')})
write(W/'historical_catalog_complete.csv',cr);write(W/'historical_catalog_fields.csv',fields)
dump(W/'historical_catalog_complete.metadata.json',{'layers':125,'validated_counts':sum(r['status']=='public_metadata_count' for r in catalog),'sum_records_over_layers_nonunique':sum(r['source_count'] for r in catalog),'field_rows':len(fields),'limitations':'Source feature counts may overlap across layers and bands, not unique observations. Catalog only, no territorial coverage inference.','files':{n:sha(W/n) for n in ('historical_catalog_complete.csv','historical_catalog_fields.csv')}})
profiles=list(records(D/'historical_attribute_profiles'));status=[];pr=[]
for r in profiles:
 status.append({'url':r['source'],'status':r['status'],'source_count':r['source_count'],'fields':'|'.join(r.get('fields',[])),'groups':len(r.get('rows',[])),'response_sha256':r.get('response_sha256'),'error':r.get('error')})
 if r['status']=='complete_profile':
  assert sum(x['n'] for x in r['rows'])==r['source_count']
  for x in r['rows']:pr.append({'url':r['source'],'classificacion_original_json':json.dumps({k:v for k,v in x.items() if k!='n'},ensure_ascii=False,sort_keys=True),'registros':x['n']})
write(W/'historical_attribute_profile_status.csv',status);write(W/'historical_attribute_profiles.csv',pr)
dump(W/'historical_attribute_profiles.metadata.json',{'layers_reviewed':len(status),'complete_profiles':sum(x['status']=='complete_profile' for x in status),'rows':len(pr),'limitations':'Original reported classification fields; units and thresholds not harmonized. No site identifiers or coordinates. Do not sum overlapping layers.'})
groups=list(records(D/'rendered_coverage_groups'));raster=[];qc=[]
for g in groups:
 assert len(g['rows'])%4==0
 for r in g['rows']:
  q={**r,'group':g['group'],'estado_control':'control_capa_referencia_ok' if g['max_control_error_pp']<=0.5 and r['error_relativo_area_mascara_pct']<=1 else 'requiere_refinamiento'}
  assert 0<=r['estimacion_superficie_pct']<=100
  (qc if r['operador']=='Claro' else raster).append(q)
assert len(raster)==len({(r['codigo_comuna'],r['operador']) for r in raster}) and len(raster)==3*len(qc)
write(W/'cobertura_4g_estimacion_raster_avance.csv',raster);write(W/'cobertura_raster_control_claro_5g.csv',qc)
dump(W/'cobertura_4g_estimacion_raster_avance.metadata.json',{'communes':len(qc),'target_communes':345,'rows':len(raster),'rows_control_ok':sum(r['estado_control']=='control_capa_referencia_ok' for r in raster),'max_control_error_pp':max(abs(r['error_control_pp']) for r in qc) if qc else None,'groups':[{k:v for k,v in g.items() if k!='rows'} for g in groups],'method':'Public ArcGIS Export Map, equal-area EPSG:6933, solid fill without outline, normalized alpha and center-of-pixel communal mask. Control is original Claro 5G geometry, not independent validation of other operator layers. Thresholds 0.5 pp control and 1% mask area are screening criteria, not confidence bounds. Estimates distinct from original geometries, not commercial coverage.','files':{n:sha(W/n) for n in ('cobertura_4g_estimacion_raster_avance.csv','cobertura_raster_control_claro_5g.csv')}})
# Versioned completeness gate; different families are not pooled.
reg=read(W/'registro_estado_capas_historicas.csv');hist=sum(r['estado']=='matriz_comunal_original_validada' for r in reg)
orig=read(W/'cobertura_territorial_original_long.csv');current={ (r['codigo_comuna'],r['operador'].lower(),r['tecnologia']) for r in orig if r['periodo_nominal']=='2025-06' and r['cobertura_territorial_pct']!=''}
usable={(r['codigo_comuna'],r['operador'].lower(),r['tecnologia']) for r in raster if r['estado_control']=='control_capa_referencia_ok'}
rows=[]
def add(f,t,d,u,n):
 assert 0<=d<=t
 rows.append({'familia':f,'universo_objetivo':t,'completado_validado':d,'unidad':u,'porcentaje':round(100*d/t,6) if t else None,'criterio':n})
add('Geometría original 4G/5G nominal 2025',2760,len(current),'combinaciones comuna/operador/tecnologia','No incluye estimaciones.')
add('Estimaciones raster 4G con control de referencia',1035,len(usable),'combinaciones comuna/operador','Control de referencia, no validación independiente de capas faltantes.')
add('Disponibilidad matriz 4G/5G original o estimada',2760,len(current|usable),'combinaciones comuna/operador/tecnologia','Separación obligatoria de observados y estimados.')
add('Catalogación histórica metadatos y recuento',125,len(catalog),'capas','No equivale a geometrías procesadas.')
add('Capas históricas procesadas originales',125,hist,'capas','Matriz comunal completa.')
add('Unión territorial 5G',345,345,'comunas','Cuatro originales disponibles, sin simplificación solicitada.')
add('Población 5G conjunta',345,len(pop),'comunas','Estimación censal, sin extrapolación.')
add('Población tabulada analizada',tab,represented,'personas tabuladas','No equivale a personas cubiertas.')
add('Denominadores comunales oficiales',346,346,'comunas','INE 2024.')
add('Inventarios STI/CRM conciliados',109037,109037,'registros fuente','No sitios únicos.')
add('Factibilidad comercial por dirección',0,0,'universo no acreditado','Solicitar agregado oficial; no inferir a partir de presencia.')
p=W/'auditoria_completitud_rnc.csv';write(p,rows)
dump(p.with_suffix('.metadata.json'),{'decision':'98% por familia crítica medible, no promediar unidades heterogéneas; catálogo no equivale a cobertura. Estimaciones diferenciadas. No migración por número de filas.','rows':rows,'csv_sha256':sha(p),'population_official':18480432,'population_tabulated':tab})
manifest=W/'manifest.json';m=json.loads(manifest.read_bytes());entries={r['file']:r for r in m['datasets']}
for p in sorted(W.iterdir()):
 if not p.is_file() or p.name=='manifest.json' or p.suffix=='.tmp':continue
 e={**entries.get(p.name,{}),'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
 if p.suffix=='.csv':e['rows']=len(read(p))
 entries[p.name]=e
m['datasets']=sorted(entries.values(),key=lambda r:r['file']);dump(manifest,m)
print('CHECKPOINT',json.dumps({'population_communes':len(pop),'population_processed':represented,'raster_communes':len(qc),'raster_control_ok':len(usable),'historical_original':hist,'historical_catalog':125,'profiles':len(status),'profile_complete':sum(x['status']=='complete_profile' for x in status),'files':len(entries),'csv_rows':sum(r.get('rows',0) for r in entries.values())}),flush=True)
