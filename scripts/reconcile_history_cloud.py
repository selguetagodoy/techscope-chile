"""Reconcile historical aggregate results from the two independent research queues.
Never count attempts, failure manifests, metadata alone, or duplicate source IDs."""
from pathlib import Path
import csv,json,hashlib,subprocess,shutil,sys
R=Path(__file__).resolve().parents[1];W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode())
def sha(b):return hashlib.sha256(b).hexdigest()
reg=read(W/'registro_estado_capas_historicas.csv')
catalog={r['url']:r for r in read(W/'historical_catalog_complete.csv')}
assert len(reg)==len(catalog)==125
sourceidx={r['url']:r for r in reg}
existing=read(W/'cobertura_historica_original_por_capa.csv')
key=lambda r:(r['codigo_comuna'],r['servicio'],r['capa'])
rows={key(r):r for r in existing};assert len(rows)==len(existing)
codes={r['codigo_comuna'] for r in read(R/'data/rnc/universo_comunal.csv')};assert len(codes)==346
new=[]
for folder in map(Path,sys.argv[1:]):
 manifest=folder/'manifest.json'
 if not manifest.is_file():continue
 m=json.loads(manifest.read_bytes());assert m['count']==len(m['layers'])
 for x in m['layers']:
  p=folder/x['file'];md=p.with_suffix('.metadata.json');meta=json.loads(md.read_bytes())
  src=meta['source'];r=sourceidx[src];c=catalog[src]
  assert src==x['source'] and sha(p.read_bytes())==meta['csv_sha256']==x['sha256']
  assert sum(z['count'] for z in meta['pages'])==meta['source_count']==int(c['source_count'])
  assert meta['boundary_sha256']=='ada06271e5f6d31e823910c9b63f20401e9076baa8ee07fcdf6a27b645d9cbe1'
  a=read(p);assert len(a)==346 and {v['codigo_comuna'] for v in a}==codes
  for v in a:
   assert v['servicio']==r['servicio'] and v['capa']==r['capa']
   pct=v['cobertura_territorial_pct']
   assert pct=='' if v['codigo_comuna']=='12202' else 0<=float(pct)<=100
  if r['estado']=='matriz_comunal_original_validada':continue
  for f in (p,md):shutil.copyfile(f,W/f.name)
  for v in a:
   z={'codigo_comuna':v['codigo_comuna'],'servicio':r['servicio'],'capa':r['capa'],'nombre_capa_original':r['nombre'],'periodo_catalogo':r['periodo_nominal'],'fuente':src,'superficie_cubierta_pct':v['cobertura_territorial_pct'],'metodo':'geometria_original_sin_simplificacion_solicitada','archivo_origen':p.name}
   assert key(z) not in rows;rows[key(z)]=z
  r['estado']='matriz_comunal_original_validada';new.append(src)
n=sum(r['estado']=='matriz_comunal_original_validada' for r in reg)
assert len(rows)==346*n,(len(rows),n)
p=W/'cobertura_historica_original_por_capa.csv';write(p,sorted(rows.values(),key=lambda r:(r['periodo_catalogo'],r['servicio'],int(r['capa']),r['codigo_comuna'])))
dump(p.with_suffix('.metadata.json'),{'rows':len(rows),'layers':n,'csv_sha256':sha(p.read_bytes()),'notes':'Unique source service/layer/CUT. Original geometry query without requested simplification. Historical scope not homologated; do not sum bands.'})
write(W/'registro_estado_capas_historicas.csv',reg)
p=W/'auditoria_completitud_rnc.csv';audit=read(p)
row=next(r for r in audit if r['familia']=='Capas históricas procesadas originales')
row.update(completado_validado=n,porcentaje=round(100*n/125,6))
write(p,audit);m=json.loads(p.with_suffix('.metadata.json').read_bytes());m.update(rows=audit,csv_sha256=sha(p.read_bytes()));dump(p.with_suffix('.metadata.json'),m)
p=W/'manifest.json';m=json.loads(p.read_bytes());old={r['file']:r for r in m['datasets']};items=[]
for f in sorted(W.iterdir()):
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 x={**old.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())}
 if f.suffix=='.csv':x['rows']=len(read(f))
 items.append(x)
m['datasets']=items;dump(p,m)
print('HISTORY_GATE',n,'of 125',round(100*n/125,2),'new',len(new),'target_reached',n>=63,'files',len(items),'rows',sum(r.get('rows',0) for r in items))
