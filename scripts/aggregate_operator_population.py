from pathlib import Path
import csv,json,hashlib,collections
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
control={r['codigo_comuna']:r for r in read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')}
universe={r['codigo_comuna']:r for r in read(R/'data/rnc/universo_comunal.csv')}
union={r['codigo_comuna']:r for r in read(W/'union_5g_poblacion_avance_comunal.csv')}
rows=[]
for p in sorted((D/'national_population_by_operator').glob('*.json')):
 a=json.loads(p.read_bytes());assert len(a)==4 and {r['operador'] for r in a}=={'Claro','Entel','Movistar','Wom'}
 for r in a:
  c=r['codigo_comuna'];assert c==p.stem and c in union
  for k in ('unidades_tabuladas','poblacion_tabulada','poblacion_oficial_ine'):assert int(r[k])==int(float(control[c][k]))
  assert int(r['viviendas_particulares_tabuladas'])==int(float(control[c]['viviendas_tabuladas']))
  for label in ('poblacion','viviendas_particulares'):
   k=label+'_estimacion_area_pct'
   if r[k] is not None:assert 0<=r[label+'_escenario_inferior_pct']<=r[k]+1e-6 and r[k]<=r[label+'_escenario_superior_pct']+1e-6<=100.000001 and r[k]<=float(union[c][k])+1e-5
  rows.append(r)
assert len(rows)==1380 and len({(r['codigo_comuna'],r['operador']) for r in rows})==1380
assert {r['codigo_comuna'] for r in rows}==set(control)-{'12202'}
p=W/'poblacion_5g_operador_comunal.csv';write(p,rows)
meta={'rows':1380,'communes':345,'operators':4,'csv_sha256':sha(p),'sources':'INE Censo 2024 and four original-response 5G layers; SHA256 per operator row','limitations':'Area allocation estimates in disclosed census polygons, not measured coverage or commercial availability. No inference for people omitted from tabulation. Operators overlap, do not sum. Antartica has no communal geometry.'}
dump(p.with_suffix('.metadata.json'),meta)
g=collections.defaultdict(list)
for r in rows:
 g[(r['operador'],r['codigo_comuna'][:2])].append(r);g[(r['operador'],'CL')].append(r)
out=[]
for (op,c),a in sorted(g.items()):
 q={'operador':op,'codigo_region':c,'region':'Chile' if c=='CL' else universe[a[0]['codigo_comuna']]['region'],'comunas_procesadas':len(a),'poblacion_oficial_ine_comunas_procesadas':sum(r['poblacion_oficial_ine'] for r in a)}
 for label,den in [('poblacion','poblacion_tabulada'),('viviendas_particulares','viviendas_particulares_tabuladas')]:
  b=[r for r in a if r[label+'_estimacion_area_pct'] is not None];n=sum(r[den] for r in b);q[den]=n
  for k in ('estimacion_area_pct','punto_interior_pct','escenario_inferior_pct','escenario_superior_pct'):
   q[label+'_'+k]=round(sum(r[den]*r[label+'_'+k] for r in b)/n,6) if n else None
 out.append(q)
assert len(out)==68
for r in out:
 if r['codigo_region']=='CL':assert r['poblacion_tabulada']==18226208 and r['viviendas_particulares_tabuladas']==7540110
p=W/'poblacion_5g_operador_agregados.csv';write(p,out)
dump(p.with_suffix('.metadata.json'),{'rows':68,'csv_sha256':sha(p),'source':'poblacion_5g_operador_comunal.csv','source_sha256':sha(W/'poblacion_5g_operador_comunal.csv'),'method':'Weighted estimates over disclosed units, four separate operators and 16 regions plus national per operator. Do not sum operators or label as official coverage.'})
manifest=W/'manifest.json';m=json.loads(manifest.read_bytes());entries={r['file']:r for r in m['datasets']}
for p in W.iterdir():
 if not p.is_file() or p.name=='manifest.json' or p.suffix=='.tmp':continue
 e={**entries.get(p.name,{}),'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
 if p.suffix=='.csv':e['rows']=len(read(p))
 entries[p.name]=e
m['datasets']=sorted(entries.values(),key=lambda r:r['file']);dump(manifest,m)
print('OPERATOR_COMPLETE',json.dumps([r for r in out if r['codigo_region']=='CL']),flush=True)
