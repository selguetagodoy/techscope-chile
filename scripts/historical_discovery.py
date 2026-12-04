from pathlib import Path
import requests,json,re,concurrent.futures,csv,hashlib
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
N=[('Coberturas_2016___2017','2016-2017'),('Coberturas_diciembre_2018','2018-12'),('Coberturas_diciembre_2019','2019-12'),('Coberturas_diciembre_2021','2021-12'),('Coberturas_diciembre_2022','2022-12')]
def get(u,p):
 r=requests.get(u,params=p,timeout=(10,30));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j
def inspect(x):
 name,period=x;u=B+'/'+name+'/MapServer'
 try:
  m=get(u,{'f':'json'});rows=[]
  for l in m.get('layers',[]):
   if l.get('subLayerIds'):continue
   rows.append({'servicio':name,'capa':l['id'],'nombre':l['name'],'periodo_nominal':period,'url':u+'/'+str(l['id']),'estado':'catalogada_no_validada_geometria'})
  print('HISTORY',name,len(rows),flush=True);return rows
 except Exception as e:print('FAIL',name,str(e)[:200],flush=True);return []
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as p:a=[r for group in p.map(inspect,N) for r in group]
if a:
 f=D/'historico_rnc_2016_2022_catalogo.csv'
 with f.open('w',encoding='utf8',newline='') as h:
  w=csv.DictWriter(h,fieldnames=list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a)
 print('TOTAL',len(a),hashlib.sha256(f.read_bytes()).hexdigest(),flush=True)
