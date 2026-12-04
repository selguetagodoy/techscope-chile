"""Independent source-level quality and completeness audit.
Counts by layer and by reported features are separate; feature totals may overlap."""
from pathlib import Path
import csv,json,hashlib,collections,re
R=Path(__file__).resolve().parents[1];W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
reg=read(W/'registro_estado_capas_historicas.csv');cat={r['url']:r for r in read(W/'historical_catalog_complete.csv')}
a=read(W/'cobertura_historica_original_por_capa.csv')
codes={r['codigo_comuna'] for r in read(R/'data/rnc/universo_comunal.csv')};assert len(codes)==346
assert len(reg)==len(cat)==125 and len({r['url'] for r in reg})==125
by=collections.defaultdict(list)
for r in a:by[r['fuente']].append(r)
checks=[]
for r in reg:
 src=r['url'];c=cat[src];n=int(c['source_count']);complete=r['estado']=='matriz_comunal_original_validada'
 q={'servicio':r['servicio'],'capa':r['capa'],'nombre_original':r['nombre'],'periodo_catalogo':r['periodo_nominal'],'fuente':src,'registros_fuente_catalogo':n,'matriz_validada':int(complete),'registros_fuente_procesados':0,'filas_comunales':0,'comunas_con_valor':0,'sha256_csv':None,'control':'pendiente'}
 if complete:
  b=by[src];assert len(b)==346 and {v['codigo_comuna'] for v in b}==codes
  names={x['archivo_origen'] for x in b};assert len(names)==1
  name=names.pop();p=(R/name) if name.startswith('data/') else (W/name)
  md=p.with_suffix('.metadata.json');m=json.loads(md.read_bytes())
  assert m['source']==src and int(m['source_count'])==n and sha(p)==m['csv_sha256']
  assert m['boundary_sha256']=='ada06271e5f6d31e823910c9b63f20401e9076baa8ee07fcdf6a27b645d9cbe1'
  batches=m.get('batches') or m.get('pages') or m.get('source_batches')
  assert batches and sum(int(x.get('count',x.get('records',0))) for x in batches)==n
  original={x['codigo_comuna']:x['cobertura_territorial_pct'] for x in read(p)}
  assert set(original)==codes
  for x in b:
   assert x['servicio']==r['servicio'] and x['capa']==r['capa']
   pct=x['superficie_cubierta_pct'];assert pct==original[x['codigo_comuna']]
   assert pct=='' if x['codigo_comuna']=='12202' else 0<=float(pct)<=100
  q.update(registros_fuente_procesados=n,filas_comunales=346,comunas_con_valor=345,sha256_csv=sha(p),control='integridad_y_recuento_verificados')
 else:assert not by[src]
 checks.append(q)
assert sum(r['filas_comunales'] for r in checks)==len(a)
p=W/'auditoria_historica_por_fuente.csv';write(p,checks)
groups=collections.defaultdict(list)
for x in checks:groups[x['periodo_catalogo']].append(x);groups['TOTAL'].append(x)
out=[]
for period,b in sorted(groups.items()):
 n=len(b);k=sum(x['matriz_validada'] for x in b);total=sum(x['registros_fuente_catalogo'] for x in b);done=sum(x['registros_fuente_procesados'] for x in b)
 out.append({'periodo_catalogo':period,'capas_catalogadas':n,'capas_procesadas':k,'pct_capas_procesadas':round(100*k/n,6),'registros_fuente_catalogados_no_unicos':total,'registros_fuente_procesados_no_unicos':done,'pct_registros_fuente_procesados':round(100*done/total,6) if total else None})
q=W/'auditoria_historica_por_periodo.csv';write(q,out)
dump(W/'auditoria_historica_integridad.metadata.json',{'files':{p.name:sha(p),q.name:sha(q)},'validated_sources':sum(x['matriz_validada'] for x in checks),'target_sources':125,'notes':'Source feature counts are not unique across overlapping bands and layers. Completion by source-layer is distinct from completion weighted by feature count. CSV integrity, metadata and batch counts validated; this does not independently re-download raw geometries.'})
mfile=W/'manifest.json';m=json.loads(mfile.read_bytes());prev={x['file']:x for x in m['datasets']};items=[]
for f in sorted(W.iterdir()):
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 e={**prev.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':e['rows']=len(read(f))
 items.append(e)
m['datasets']=items;dump(mfile,m)
print('HISTORICAL_QA',json.dumps(out,ensure_ascii=True),flush=True)
