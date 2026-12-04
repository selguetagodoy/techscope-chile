"""Snapshot 4G population results only after denominator and source checks.
Regional estimates use processed census units; never extrapolate incomplete groups."""
from pathlib import Path
import csv,json,hashlib,collections
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 if not rows:return
 t=p.with_suffix('.tmp')
 with t.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 t.replace(p)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
control={r['codigo_comuna']:r for r in read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')}
universe={r['codigo_comuna']:r for r in read(R/'data/rnc/universo_comunal.csv')}
ops=['Claro','Entel','Movistar','Wom'];root=D/'national_population_4g'
rows=[];union=[]
for op in ops+['Union']:
 folder=root/op
 for f in sorted(folder.glob('[0-9]*.json')):
  r=json.loads(f.read_bytes());c=r['codigo_comuna'];assert c==f.stem and c in control and c!='12202'
  for k in ('unidades_tabuladas','poblacion_tabulada','poblacion_oficial_ine'):assert int(r[k])==int(float(control[c][k]))
  assert int(r['viviendas_particulares_tabuladas'])==int(float(control[c]['viviendas_tabuladas']))
  for label in ('poblacion','viviendas_particulares'):
   k=label+'_estimacion_area_pct';v=r[k]
   if v is not None:assert 0<=r[label+'_escenario_inferior_pct']<=v+1e-6 and v<=r[label+'_escenario_superior_pct']+1e-6 and r[label+'_escenario_superior_pct']<=100
  if op=='Union':union.append(r)
  else:
   m=json.loads((folder/'source.metadata.json').read_bytes())
   assert r['source_sha256']==m['source_sha256'] and r['metodo_geometria']==m['method'] and r['operador']==op
   rows.append(r)
assert len({(r['codigo_comuna'],r['operador']) for r in rows})==len(rows)<=1380
assert len({r['codigo_comuna'] for r in union})==len(union)<=345
if rows:
 p=W/'poblacion_4g_operador_comunal.csv';write(p,rows)
 dump(p.with_suffix('.metadata.json'),{'rows':len(rows),'target_rows':1380,'source':'INE 2024 public tabulated units and Claro original geometry / Entel, Movistar, WOM quantized source PBF','csv_sha256':sha(p),'limitations':'Area-allocation estimates, not official measured coverage or commercial availability; no national extrapolation from incomplete groups.'})
if union:
 p=W/'union_4g_poblacion_comunal.csv';write(p,union)
 dump(p.with_suffix('.metadata.json'),{'rows':len(union),'target_rows':345,'csv_sha256':sha(p),'notes':'Geometric union of original and quantized vector source representations. Population and dwelling estimates area-allocated within disclosed census units. No sum of operators.'})
g=collections.defaultdict(list)
for r in rows+[{**r,'operador':'Union'} for r in union]:
 g[(r['operador'],r['codigo_comuna'][:2])].append(r);g[(r['operador'],'CL')].append(r)
agg=[]
for (op,reg),a in sorted(g.items()):
 codes=[c for c in control if reg=='CL' or c[:2]==reg]
 q={'operador':op,'codigo_region':reg,'region':'Chile' if reg=='CL' else universe[a[0]['codigo_comuna']]['region'],'comunas_procesadas':len(a),'comunas_analizables':len([c for c in codes if c!='12202']),'poblacion_tabulada_universo':sum(int(float(control[c]['poblacion_tabulada'] or 0)) for c in codes)}
 for label,den in [('poblacion','poblacion_tabulada'),('viviendas_particulares','viviendas_particulares_tabuladas')]:
  b=[r for r in a if r[label+'_estimacion_area_pct'] is not None];n=sum(r[den] for r in b);q[den+'_procesada']=n
  for k in ('estimacion_area_pct','punto_interior_pct','escenario_inferior_pct','escenario_superior_pct'):
   q[label+'_'+k]=round(sum(r[den]*r[label+'_'+k] for r in b)/n,6) if n else None
 q['representacion_poblacion_tabulada_pct']=round(100*q['poblacion_tabulada_procesada']/q['poblacion_tabulada_universo'],6) if q['poblacion_tabulada_universo'] else None
 agg.append(q)
if agg:
 p=W/'poblacion_4g_agregados_avance.csv';write(p,agg)
 dump(p.with_suffix('.metadata.json'),{'rows':len(agg),'csv_sha256':sha(p),'notes':'Weighted estimates over processed disclosed units; each operator and union are separate; incomplete groups not representative by default.'})
p=W/'auditoria_completitud_rnc.csv';a=read(p);a=[r for r in a if r['familia'] not in ('Población 4G por operador','Población 4G conjunta')]
for fam,den,num in [('Población 4G por operador',1380,len(rows)),('Población 4G conjunta',345,len(union))]:
 a.append({'familia':fam,'universo_objetivo':den,'completado_validado':num,'unidad':'combinaciones comuna/operador' if den==1380 else 'comunas','porcentaje':round(100*num/den,6),'criterio':'Estimación censal con geometría fuente; no medición directa ni extrapolación.'})
write(p,a);m=json.loads(p.with_suffix('.metadata.json').read_bytes());m.update(rows=a,csv_sha256=sha(p));dump(p.with_suffix('.metadata.json'),m)
p=W/'manifest.json';m=json.loads(p.read_bytes());old={r['file']:r for r in m['datasets']};items=[]
for f in sorted(W.iterdir()):
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 x={**old.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':x['rows']=len(read(f))
 items.append(x)
m['datasets']=items;dump(p,m)
print('4G_POP_CHECKPOINT',len(rows),'UNION',len(union),'FILES',len(items),'CSV_ROWS',sum(r.get('rows',0) for r in items),flush=True)
