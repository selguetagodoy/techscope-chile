"""Validate direct quantized vectors against source area and compare the independent raster estimate."""
from pathlib import Path
import csv,json,hashlib,shutil,statistics,math
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
source=json.loads((D/'pbf_source_area_control.json').read_bytes());src={(r['operator'],r['technology']):r for r in source}
control=D/'pbf_coverage_fast/Claro_5G_pbf_comunal.csv';original_control=D/'pbf_coverage_communal/Claro_5G_pbf_comunal.csv'
assert sha(control)==sha(original_control)
q=[]
for p in sorted((D/'pbf_coverage_fast').glob('*_4G_pbf_comunal.csv')):
 md=p.with_suffix('.metadata.json')
 if not md.exists():continue
 m=json.loads(md.read_bytes());a=read(p);assert len(a)==346 and sha(p)==m['csv_sha256']
 op=a[0]['operador'];t=a[0]['tecnologia'];assert t=='4G' and op in ('Entel','Movistar','Wom')
 r=src[(op,t)]
 assert m['source_area_relative_error']<.0001 and m['source_area_response_sha256']==r['response_sha256']
 assert m['source_reported_area']==r['reported_area'] and m['scale_m']==[.0001,.0001]
 assert m['pbf_sha256']==sha(D/f'{op}_{t}_native_response.pbf')
 for f in (p,md):shutil.copyfile(f,D/'pbf_coverage_communal'/f.name)
 print('PROMOTED_QUANTIZED',op,m['source_area_relative_error'],flush=True)
 q.extend(a)
if q:
 raster={(r['codigo_comuna'],r['operador'],r['tecnologia']):r for r in read(W/'cobertura_4g_estimacion_raster_avance.csv')}
 rows=[]
 for r in q:
  if r['cobertura_territorial_pct']=='':continue
  b=raster.get((r['codigo_comuna'],r['operador'],r['tecnologia']))
  if b:
   v=float(r['cobertura_territorial_pct']);est=float(b['estimacion_superficie_pct'])
   rows.append({'codigo_comuna':r['codigo_comuna'],'operador':r['operador'],'tecnologia':r['tecnologia'],'vector_pbf_pct':v,'estimacion_raster_pct':est,'diferencia_raster_menos_vector_pp':round(est-v,6),'error_absoluto_pp':round(abs(est-v),6),'pixel_m':b['pixel_m']})
 if rows:
  p=W/'comparacion_vector_pbf_raster_4g.csv';write(p,rows)
  summary=[]
  for op in sorted({r['operador'] for r in rows}):
   a=[r['error_absoluto_pp'] for r in rows if r['operador']==op];a.sort()
   summary.append({'operador':op,'comunas_con_ambos_metodos':len(a),'mae_pp':round(statistics.mean(a),6),'mediana_pp':round(statistics.median(a),6),'p95_empirico_pp':a[math.ceil(.95*len(a))-1],'max_error_pp':max(a)})
  write(W/'comparacion_vector_pbf_raster_4g_resumen.csv',summary)
  dump(p.with_suffix('.metadata.json'),{'rows':len(rows),'csv_sha256':sha(p),'summary':summary,'notes':'Comparison between two different representations of source coverage: quantized vector and rendered-map estimate. No inference of commercial coverage or statistical uncertainty.'})
  print('RASTER_COMPARISON',json.dumps(summary),flush=True)
# Keep source area attributes in the warehouse without presenting them as terrestrial areas.
for r in source:r['status']='attribute_projected_3857_control_verified_for_claro_5g; others_checked_when_geometry_ready'
dump(W/'pbf_source_area_control.json',source)
print('COMPLETE',len(q)//346,flush=True)
