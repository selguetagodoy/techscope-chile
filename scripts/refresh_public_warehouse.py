"""Add completed research products to the public warehouse, preserving source lineage."""
from pathlib import Path
import csv,json,hashlib,shutil
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pre=read(D/'historical_totals_preflight.csv')
assert len(pre)==28 and all(x['estado_consulta']=='publica_validada' for x in pre)
assert len({(x['servicio'],x['capa']) for x in pre})==28
shutil.copyfile(D/'historical_totals_preflight.csv',W/'historical_totals_preflight.csv')
registry=read(W/'registro_estado_capas_historicas.csv')
sources={r['url']:r for r in registry}
long=read(W/'cobertura_territorial_original_long.csv')
key=lambda r:(r['codigo_comuna'],r['operador'],r['tecnologia'],r['periodo_nominal'])
allrows={key(x):x for x in long}
assert len(allrows)==len(long)
for p in sorted((D/'historical_series').glob('*.csv')):
 md=p.with_suffix('.metadata.json')
 if not md.exists():continue
 m=json.loads(md.read_bytes());a=read(p)
 assert sha(p)==m['csv_sha256'] and len(a)==346 and len({r['codigo_comuna'] for r in a})==346
 assert m['source'] in sources
 for r in a:
  v=r['cobertura_territorial_pct'];assert v=='' if r['codigo_comuna']=='12202' else 0<=float(v)<=100
  allrows[key(r)]={'codigo_comuna':r['codigo_comuna'],'operador':r['operador'],'tecnologia':r['tecnologia'],'periodo_nominal':r['periodo_nominal'],'superficie_comunal_km2':r['superficie_comunal_km2'],'cobertura_territorial_pct':v,'metodo':'geometria_original_sin_simplificacion_solicitada','fuente_archivo':'data/rnc/research-warehouse/'+p.name,'alcance':'historico_no_homologado'}
 for f in (p,md):shutil.copyfile(f,W/f.name)
 sources[m['source']]['estado']='matriz_comunal_original_validada'
write(W/'registro_estado_capas_historicas.csv',registry)
write(W/'cobertura_territorial_original_long.csv',sorted(allrows.values(),key=lambda r:(r['periodo_nominal'],r['operador'],r['tecnologia'],r['codigo_comuna'])))
print('HISTORICAL_ROWS',len(allrows),'PROCESSED',sum(r['estado']=='matriz_comunal_original_validada' for r in registry),flush=True)
u=D/'union_5g_original_comunal.csv';m=u.with_suffix('.metadata.json')
if u.exists() and m.exists():
 meta=json.loads(m.read_bytes());a=read(u)
 assert sha(u)==meta['csv_sha256'] and len(a)==346 and len({r['codigo_comuna'] for r in a})==346
 for f in (u,m):shutil.copyfile(f,W/f.name)
 print('UNION_IMPORTED',len(a),flush=True)
# Retain every existing metadata key, including archive entry counts.
p=W/'manifest.json';m=json.loads(p.read_bytes());previous={r['file']:r for r in m['datasets']}
m['datasets']=[]
for f in sorted(W.iterdir()):
 if not f.is_file() or f.name=='manifest.json':continue
 r={**previous.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':r['rows']=len(read(f))
 m['datasets'].append(r)
p.write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('WAREHOUSE',len(m['datasets']),sum(r.get('rows',0) for r in m['datasets']),flush=True)
