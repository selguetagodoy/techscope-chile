from pathlib import Path
import csv,json,hashlib,subprocess
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
control={r['codigo_comuna']:r for r in read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')}
rows=[json.loads(p.read_bytes()) for p in sorted((D/'national_population_union').glob('*.json'))]
assert len(rows)==len({r['codigo_comuna'] for r in rows}) and len(rows)<=345
for r in rows:
 c=control[r['codigo_comuna']]
 for k in ('unidades_tabuladas','poblacion_tabulada','poblacion_oficial_ine'):
  key=k if k!='poblacion_oficial_ine' else k
  assert float(r[k])==float(c[key]),r['codigo_comuna']
 for k in ('poblacion','viviendas_particulares'):
  lo=r[k+'_escenario_inferior_pct'];v=r[k+'_estimacion_area_pct'];hi=r[k+'_escenario_superior_pct']
  if v is not None:assert 0<=lo<=v+1e-6 and v<=hi+1e-6 and hi<=100
p=W/'union_5g_poblacion_avance_comunal.csv';write(p,rows)
m={'source':'INE Censo2024_v2/FeatureServer/5 and SUBTEL four original response geometries','method':'Area allocation inside tabulated census polygons, four-operator union clipped to commune; estimates, not commercial or official coverage. No national extrapolation. Sample intentionally alternates high-population and small communes, not probability sampling.','communes':len(rows),'target_communes':345,'tabulated_population_processed':int(sum(r['poblacion_tabulada'] for r in rows)),'tabulated_population_universe':18226208,'csv_sha256':sha(p),'geometry_metadata_sha256':sha(D/'union_5g_original_comunal.metadata.json')}
(W/'union_5g_poblacion_avance_comunal.metadata.json').write_bytes((json.dumps(m,indent=2)+'\n').encode('utf8'))
subprocess.run(['py','-3',str(D/'audit_rnc_completeness.py')],check=True)
manifest=W/'manifest.json';a=json.loads(manifest.read_bytes());entries={r['file']:r for r in a['datasets']}
for p in W.iterdir():
 if not p.is_file() or p.name=='manifest.json':continue
 e={**entries.get(p.name,{}),'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
 if p.suffix=='.csv':e['rows']=len(read(p))
 entries[p.name]=e
a['datasets']=sorted(entries.values(),key=lambda x:x['file']);manifest.write_bytes((json.dumps(a,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('SNAPSHOT',json.dumps(m),flush=True)
