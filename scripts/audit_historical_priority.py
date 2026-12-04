"""Classify historical sources by analytical priority without changing the original completeness gate."""
from pathlib import Path
import csv,json,hashlib,re,collections
R=Path(__file__).resolve().parents[1];W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
a=read(W/'registro_estado_capas_historicas.csv');cat={r['url']:r for r in read(W/'historical_catalog_complete.csv')}
assert len(a)==len(cat)==125 and len({r['url'] for r in a})==125
out=[]
for r in a:
 m=re.search(r'_(2G|3G|4G|5G)_Dic(\d{4})$',r['nombre'],re.I)
 total=bool(m);tech=m.group(1).upper() if m else re.search(r'_(2G|3G|4G|5G)_',r['nombre'],re.I).group(1).upper()
 if total and tech in ('4G','5G'):
  priority='A_actualidad_longitudinal' if r['periodo_nominal'] in ('2022-12','2023-12') else 'B_serie_historica_4G_5G'
 elif total:priority='C_transicion_2G_3G'
 else:priority='D_frecuencia_complementaria'
 out.append({'servicio':r['servicio'],'capa':r['capa'],'nombre_original':r['nombre'],'periodo_catalogo':r['periodo_nominal'],'tecnologia':tech,'tipo':'total_tecnologia' if total else 'banda_especifica','prioridad_analitica_propuesta':priority,'estado':r['estado'],'registros_fuente_catalogados':cat[r['url']]['source_count'],'fuente':r['url']})
assert len([x for x in out if x['tipo']=='total_tecnologia'])==68
p=W/'prioridades_historicas_rnc.csv';write(p,out)
groups=collections.defaultdict(list)
for x in out:groups[x['prioridad_analitica_propuesta']].append(x);groups['TOTAL'].append(x)
summary=[]
for name,b in sorted(groups.items()):
 done=sum(x['estado']=='matriz_comunal_original_validada' for x in b)
 summary.append({'prioridad':name,'capas_catalogadas':len(b),'capas_validadas':done,'porcentaje':round(100*done/len(b),6)})
q=W/'prioridades_historicas_rnc_resumen.csv';write(q,summary)
dump(W/'prioridades_historicas_rnc.metadata.json',{'files':{p.name:sha(p),q.name:sha(q)},'notes':'Proposed analytical prioritization only. Existing 125-layer completeness gate unchanged. No assertion of frequency layer redundancy or temporal comparability; bands may provide independent analytical value. The current nominal 2025 4G/5G census and territorial matrices are separate from this historical catalog.'})
mf=W/'manifest.json';m=json.loads(mf.read_bytes());prev={r['file']:r for r in m['datasets']};items=[]
for f in sorted(W.iterdir()):
 if not f.is_file() or f.name=='manifest.json' or f.suffix=='.tmp':continue
 x={**prev.get(f.name,{}),'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
 if f.suffix=='.csv':x['rows']=len(read(f))
 items.append(x)
m['datasets']=items;dump(mf,m)
print('PRIORITY_AUDIT',json.dumps(summary,ensure_ascii=True),'FILES',len(items),flush=True)
