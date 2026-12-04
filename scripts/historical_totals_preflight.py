from pathlib import Path
import requests,csv,json,concurrent.futures,hashlib
D=Path(__file__).parent
p=D/'techscope-census-research/data/rnc/research-warehouse/registro_estado_capas_historicas.csv'
with p.open(encoding='utf8') as f:a=list(csv.DictReader(f))
# Technology totals only, not frequency-specific sublayers.
import re
a=[r for r in a if re.search(r'_(?:2G|3G|4G|5G)_Dic202[23]$',r['nombre'],re.I)]
def check(r):
 try:
  u=r['url'];m=requests.get(u,params={'f':'json'},timeout=20);m.raise_for_status();j=m.json()
  c=requests.get(u+'/query',params={'where':'1=1','returnCountOnly':'true','f':'json'},timeout=25);c.raise_for_status();k=c.json()
  assert 'count' in k and j.get('geometryType')=='esriGeometryPolygon'
  return {**r,'registros_fuente':k['count'],'capabilities':j.get('capabilities'),'metadata_sha256':hashlib.sha256(m.content).hexdigest(),'estado_consulta':'publica_validada'}
 except Exception as e:return {**r,'registros_fuente':None,'capabilities':None,'metadata_sha256':None,'estado_consulta':'error_'+type(e).__name__}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 rows=[]
 for r in pool.map(check,a):
  rows.append(r);print(r['nombre'],r['registros_fuente'],r['estado_consulta'],flush=True)
p=D/'historical_totals_preflight.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
print('TOTAL',len(rows),sum(x['estado_consulta']=='publica_validada' for x in rows),flush=True)
