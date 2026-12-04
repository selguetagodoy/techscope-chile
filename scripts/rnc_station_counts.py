import csv,requests,json,hashlib
from pathlib import Path
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
S=requests.Session()
S.headers['User-Agent']='TechScope-Chile public research'
def get(u,p):
 r=S.get(u,params=p,timeout=45);r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j,r.content
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:universe={r['codigo_comuna']:r for r in csv.DictReader(f)}
rows=[];meta=[]
for op in ('Claro','Entel','Movistar','Wom'):
 u=f'{B}/Estaciones_Base_{op}/MapServer/0/query'
 p={'where':'1=1','groupByFieldsForStatistics':'cut','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
 j,raw=get(u,p);assert not j.get('exceededTransferLimit')
 count=get(u,{'where':'1=1','returnCountOnly':'true','f':'json'})[0]['count']
 totals={};unknown=0
 for f in j['features']:
  a=f['attributes'];n=a['n']
  try:c=str(int(a['cut'])).zfill(5)
  except (TypeError,ValueError):c=''
  if c in universe:totals[c]=totals.get(c,0)+n
  else:unknown+=n
 assert sum(totals.values())+unknown==count
 for c in sorted(universe):
  rows.append({'codigo_comuna':c,'operador':op,'registros_estaciones_base':totals.get(c,0),'periodo':'no_acreditado'})
 meta.append({'operador':op,'fuente':u,'registros':count,'registros_cut_valido':sum(totals.values()),'registros_cut_no_asignado':unknown,'sha256_response':hashlib.sha256(raw).hexdigest(),'comunas_con_registro':len(totals)})
 print('STATIONS',op,count,unknown,len(totals),flush=True)
out=D/'rnc_estaciones_base_comunal.csv'
with out.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
(D/'rnc_estaciones_base_comunal.metadata.json').write_text(json.dumps({'layers':meta,'rows':len(rows),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'note':'Registros de la capa, no sitios fisicos unicos ni estaciones activas verificadas. Fecha no acreditada. Cero indica ausencia de registros asignados a ese CUT, no ausencia de infraestructura. No sumar con otros inventarios.'},indent=2),encoding='utf8')
