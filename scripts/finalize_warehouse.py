from pathlib import Path
import csv,json,hashlib,collections,shutil
D=Path(__file__).parent;R=D/'techscope-census-research';out=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=out/'crm_estaciones_2025_07_cut_audit.csv';rows=read(p)
official={r['codigo_comuna']:r for r in read(D/'censo2024_reconciliacion_comunal.csv')}
aliases={('Coihayque','11','11101'):'11101',('El Olivar','06','06111'):'06111'}
assert official['11101']['comuna']=='Coihaique' and official['06111']['comuna']=='Olivar'
for r in rows:
 if not r['codigo_comuna']:
  k=(r['comuna_original'],r['region_codigo_original'],r['codigo_com_original'])
  if k in aliases:
   c=aliases[k];assert c==str(int(r['codigo_ine_original'])).zfill(5)
   r['codigo_comuna']=c;r['estado']='alias_explicito_y_doble_codigo'
assert sum(int(r['registros']) for r in rows)==58131
assert all(r['codigo_comuna'] in official for r in rows)
write(p,rows)
g=collections.defaultdict(int)
for r in rows:g[(r['codigo_comuna'],r['empresa_original'])]+=int(r['registros'])
q=out/'crm_estaciones_2025_07_cut_conciliado.csv'
write(q,[{'codigo_comuna':c,'empresa_original':op,'registros':n,'periodo_nominal':'2025-07'} for (c,op),n in sorted(g.items())])
mp=out/'crm_estaciones_2025_07_cut_conciliado.metadata.json';m=json.loads(mp.read_bytes());m.update(rows=len(g),records_valid_cut=sum(g.values()),records_unassigned=0,communes=len({c for c,op in g}),method=m['method']+' Explicit aliases Coihayque/Coihaique and El Olivar/Olivar verified by region and both source codes.',files={p.name:sha(p),q.name:sha(q)})
mp.write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('CRM_FINAL',len(g),sum(g.values()),m['communes'],flush=True)
# Import only complete historical layer outputs with matching metadata and checksums.
for p in sorted((D/'historical_series').glob('*.csv')):
 m=p.with_suffix('.metadata.json')
 if not m.exists():continue
 j=json.loads(m.read_bytes());assert sha(p)==j['csv_sha256'] and len(read(p))==346
 for f in (p,m):shutil.copyfile(f,out/f.name)
 print('HISTORY_IMPORTED',p.name,j['positive_communes'],flush=True)
# A separate long table of complete original-geometry communal coverage layers.
src=R/'data/rnc'
spec=[(src/'rnc-original/cobertura_5g_geometria_original.csv','2025-06'),(src/'rnc-fixed/cobertura_claro_4g_original.csv','2025-06'),(src/'rnc-length-history/wom_5g_dic2023_territorial.csv','2023-12')]
spec.extend((p,p.stem.split('_')[-1]) for p in out.glob('*_5g_*.csv'))
combined=[]
for path,period in spec:
 a=read(path)
 for r in a:
  v=r.get('cobertura_territorial_pct')
  assert r['codigo_comuna'] in official
  assert v in ('',None) if r['codigo_comuna']=='12202' else 0<=float(v)<=100
  combined.append({'codigo_comuna':r['codigo_comuna'],'operador':r['operador'],'tecnologia':r['tecnologia'],'periodo_nominal':period,'superficie_comunal_km2':r.get('superficie_comunal_km2'),'cobertura_territorial_pct':v,'metodo':'geometria_original_sin_simplificacion_solicitada','fuente_archivo':path.relative_to(R).as_posix(),'alcance':'historico_no_homologado'})
keys={(r['codigo_comuna'],r['operador'],r['tecnologia'],r['periodo_nominal']) for r in combined}
assert len(keys)==len(combined) and len(combined)%346==0
write(out/'cobertura_territorial_original_long.csv',sorted(combined,key=lambda r:(r['periodo_nominal'],r['operador'],r['tecnologia'],r['codigo_comuna'])))
print('COVERAGE_LONG',len(combined),'LAYERS',len(combined)//346,flush=True)
# Rebuild manifest with complete new products, retaining upstream pinned references.
m=json.loads((out/'manifest.json').read_bytes());m['datasets']=[]
for p in sorted(out.glob('*')):
 if p.is_file() and p.name!='manifest.json':
  x={'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
  if p.suffix=='.csv':x['rows']=len(read(p))
  m['datasets'].append(x)
(out/'manifest.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('MANIFEST',len(m['datasets']),flush=True)
