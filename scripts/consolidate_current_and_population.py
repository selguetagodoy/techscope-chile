"""Consolidate current coverage with explicit observed/estimated/missing flags and weighted census summaries."""
from pathlib import Path
import csv,json,hashlib,collections,math
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
u={r['codigo_comuna']:r for r in read(R/'data/rnc/universo_comunal.csv')}
assert len(u)==346
original={(r['codigo_comuna'],r['operador'].lower(),r['tecnologia']):r for r in read(W/'cobertura_territorial_original_long.csv') if r['periodo_nominal']=='2025-06'}
raster={(r['codigo_comuna'],r['operador'].lower(),r['tecnologia']):r for r in read(W/'cobertura_4g_estimacion_raster_avance.csv')}
control={r['codigo_comuna']:r for r in read(W/'cobertura_raster_control_claro_5g.csv')}
extra={}
for p in (D/'rendered_extra_controls').glob('*.json'):
 try:j=json.loads(p.read_bytes())
 except json.JSONDecodeError:continue
 if j['status']=='complete':
  for r in j['rows']:extra[r['codigo_comuna']]={**r,'image_sha256':j['image_sha256'],'source':j['source'],'max_group_error_pp':j['max_error_pp']}
if extra:
 write(W/'cobertura_raster_control_adicional.csv',sorted(extra.values(),key=lambda r:r['codigo_comuna']))
# Preserve estimates even if pending control; do not mark as quality-screened where controls are nonpositive.
rows=[]
for c in sorted(u):
 for op in ('claro','entel','movistar','wom'):
  for t in ('4G','5G'):
   k=c,op,t;a=original.get(k);b=raster.get(k);q=control.get(c);e=extra.get(c)
   val=None;method='sin_dato';status='pendiente'
   if a and a['cobertura_territorial_pct']!='':
    val=float(a['cobertura_territorial_pct']);method='vector_original_sin_simplificacion_solicitada';status='original_preliminar'
   elif b:
    val=float(b['estimacion_superficie_pct']);method='estimacion_raster_export_map'
    positive=(q and float(q['original_control_pct'])>.1) or (e and e['vector_pct']>.1)
    primary_ok=b['estado_control']=='control_capa_referencia_ok'
    extra_ok=e is not None and e['max_group_error_pp']<=.5
    status='estimacion_control_positivo' if primary_ok and positive and (not e or extra_ok) else 'estimacion_control_no_positivo_o_pendiente'
   elif c=='12202':status='sin_geometria_comunal'
   rows.append({'codigo_comuna':c,'comuna':u[c]['comuna'],'region':u[c]['region'],'operador':op.title(),'tecnologia':t,'periodo_nominal':'2025-06','superficie_cubierta_pct':val,'metodo':method,'estado':status,'pixel_m':b['pixel_m'] if b else None,'error_area_mascara_pct':b['error_relativo_area_mascara_pct'] if b else None,'error_control_claro_5g_pp':q['error_control_pp'] if q and b else None,'error_control_adicional_pp':e['error_pp'] if e and b else None,'fuente':a['fuente_archivo'] if a and val is not None and method.startswith('vector') else f'https://licancabur.subtel.gob.cl/server/rest/services/{op.title()}_{t}_jun25_RNC/MapServer/export' if b else None,'sha256_imagen_raster':b['image_sha256'] if b else None})
assert len(rows)==2768 and len({(x['codigo_comuna'],x['operador'],x['tecnologia']) for x in rows})==2768
p=W/'cobertura_actual_4g_5g_matriz_completa.csv';write(p,rows)
counts=collections.Counter(x['estado'] for x in rows)
dump(p.with_suffix('.metadata.json'),{'rows':len(rows),'status_counts':dict(counts),'csv_sha256':sha(p),'notes':'Complete structural universe, not complete observations. Original and raster estimates distinct. Positive reference screen uses original geometry on a different coverage layer; not independent validation of missing 4G vectors. Unavailable values are null; no commercial coverage inference.'})
# Weighted summaries only over processed, disclosed population. No extrapolation.
a=read(W/'union_5g_poblacion_avance_comunal.csv')
control={r['codigo_comuna']:r for r in read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')}
groups=collections.defaultdict(list)
for c,r in control.items():groups[c[:2]].append(c)
groups['CL']=list(control)
indexed={r['codigo_comuna']:r for r in a}
out=[]
for code,codes in sorted(groups.items()):
 observed=[indexed[c] for c in codes if c in indexed]
 row={'codigo_region':code,'region':'Chile' if code=='CL' else u[codes[0]]['region'],'comunas_oficiales':len(codes),'comunas_procesadas':len(observed),'poblacion_oficial_ine':sum(int(float(control[c]['poblacion_oficial_ine'])) for c in codes),'poblacion_tabulada_total':sum(int(float(control[c]['poblacion_tabulada'] or 0)) for c in codes)}
 for label,den in [('poblacion','poblacion_tabulada'),('viviendas_particulares','viviendas_particulares_tabuladas')]:
  valid=[r for r in observed if r[label+'_estimacion_area_pct']!='']
  weight=sum(float(r[den]) for r in valid);row[den+'_procesada']=int(weight)
  for m in ('estimacion_area_pct','punto_interior_pct','escenario_inferior_pct','escenario_superior_pct'):
   row[label+'_'+m]=round(sum(float(r[den])*float(r[label+'_'+m]) for r in valid)/weight,6) if weight else None
 row['representacion_poblacion_tabulada_pct']=round(100*row['poblacion_tabulada_procesada']/row['poblacion_tabulada_total'],6) if row['poblacion_tabulada_total'] else None
 out.append(row)
p=W/'union_5g_poblacion_agregados_avance.csv';write(p,out)
dump(p.with_suffix('.metadata.json'),{'rows':len(out),'csv_sha256':sha(p),'source':'union_5g_poblacion_avance_comunal.csv','source_sha256':sha(W/'union_5g_poblacion_avance_comunal.csv'),'notes':'Weighted estimates among processed disclosed census units only. National and regional incomplete universes may differ. No extrapolation to unrepresented people. Not official coverage nor statistical confidence intervals.'})
manifest=W/'manifest.json';m=json.loads(manifest.read_bytes());entries={r['file']:r for r in m['datasets']}
for p in W.iterdir():
 if not p.is_file() or p.name=='manifest.json' or p.suffix=='.tmp':continue
 e={**entries.get(p.name,{}),'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
 if p.suffix=='.csv':e['rows']=len(read(p))
 entries[p.name]=e
m['datasets']=sorted(entries.values(),key=lambda r:r['file']);dump(manifest,m)
print('CURRENT',dict(counts),'POP_NATIONAL',json.dumps(next(r for r in out if r['codigo_region']=='CL')),flush=True)
