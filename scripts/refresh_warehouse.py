from pathlib import Path
import csv,json,hashlib,collections,shutil
D=Path(__file__).parent;R=D/'techscope-census-research';out=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
a=read(out/'sti_estaciones_2024_04_05_comuna_empresa_tecnologia.csv')
b=read(out/'crm_estaciones_2025_07_comuna_empresa_tecnologia.csv')
g=collections.defaultdict(int)
for rows,period,source,tech in [(a,'2024-04/05','STI','tecnologia_original'),(b,'2025-07','CRM','tecnologia')]:
 for x in rows:
  assert x['codigo_comuna'] and x[tech] in ('2G','3G','4G','5G')
  g[(period,source,x['codigo_comuna'],x['empresa_original'],x[tech])]+=int(x['registros'])
outrows=[{'periodo':p,'inventario':s,'codigo_comuna':c,'empresa_original':o,'tecnologia':t,'registros':n,'estado_comparabilidad':'universos_no_homologados'} for (p,s,c,o,t),n in sorted(g.items())]
assert sum(x['registros'] for x in outrows if x['inventario']=='STI')==50906
assert sum(x['registros'] for x in outrows if x['inventario']=='CRM')==58131
assert all(len({x['codigo_comuna'] for x in outrows if x['inventario']==s})==346 for s in ('STI','CRM'))
p=out/'estaciones_long_2024_2025.csv';write(p,outrows)
meta={'rows':len(outrows),'sources':{'STI':{'period':'2024-04/05 nominal','records':50906,'file':'sti_estaciones_2024_04_05_comuna_empresa_tecnologia.csv'},'CRM':{'period':'2025-07 confirmed source field','records':58131,'file':'crm_estaciones_2025_07_comuna_empresa_tecnologia.csv'}},'csv_sha256':sha(p),'notes':'Do not add inventories across periods or infer growth without source universe reconciliation. Record counts are not unique sites or connections. Keep original company labels.'}
(out/'estaciones_long_2024_2025.metadata.json').write_bytes((json.dumps(meta,indent=2)+'\n').encode('utf8'))
print('STATION_LONG',len(outrows),flush=True)
# Import fully validated historical outputs, including newly completed layers.
for p in sorted((D/'historical_series').glob('*.csv')):
 m=p.with_suffix('.metadata.json')
 if not m.exists():continue
 j=json.loads(m.read_bytes());assert sha(p)==j['csv_sha256'] and len(read(p))==346
 for f in (p,m):shutil.copyfile(f,out/f.name)
 print('HISTORY',p.name,j['positive_communes'],flush=True)
src=R/'data/rnc'
spec=[(src/'rnc-original/cobertura_5g_geometria_original.csv','2025-06'),(src/'rnc-fixed/cobertura_claro_4g_original.csv','2025-06'),(src/'rnc-length-history/wom_5g_dic2023_territorial.csv','2023-12')]
spec.extend((p,p.stem.split('_')[-1]) for p in out.glob('*_5g_*.csv'))
combined=[]
for p,period in spec:
 for r in read(p):
  v=r.get('cobertura_territorial_pct')
  assert v in ('',None) if r['codigo_comuna']=='12202' else 0<=float(v)<=100
  combined.append({'codigo_comuna':r['codigo_comuna'],'operador':r['operador'],'tecnologia':r['tecnologia'],'periodo_nominal':period,'superficie_comunal_km2':r.get('superficie_comunal_km2'),'cobertura_territorial_pct':v,'metodo':'geometria_original_sin_simplificacion_solicitada','fuente_archivo':p.relative_to(R).as_posix(),'alcance':'historico_no_homologado'})
assert len(combined)%346==0 and len({(x['codigo_comuna'],x['operador'],x['tecnologia'],x['periodo_nominal']) for x in combined})==len(combined)
write(out/'cobertura_territorial_original_long.csv',sorted(combined,key=lambda r:(r['periodo_nominal'],r['operador'],r['tecnologia'],r['codigo_comuna'])))
print('COVERAGE_LONG',len(combined),len(combined)//346,flush=True)
m=json.loads((out/'manifest.json').read_bytes());prior={x['file']:x for x in m['datasets']};m['datasets']=[]
for p in sorted(out.glob('*')):
 if p.is_file() and p.name!='manifest.json':
  x={'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
  if p.suffix=='.csv':x['rows']=len(read(p))
  if 'sha256_before_line_ending_normalization' in prior.get(p.name,{}):x['sha256_before_line_ending_normalization']=prior[p.name]['sha256_before_line_ending_normalization']
  m['datasets'].append(x)
(out/'manifest.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('MANIFEST',len(m['datasets']),'CSV_ROWS',sum(x.get('rows',0) for x in m['datasets']),flush=True)
