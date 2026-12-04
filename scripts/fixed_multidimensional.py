"""Read-only grouped profiles of public fixed network layers, preserving source categories."""
from pathlib import Path
import csv,json,hashlib,requests,time
D=Path(__file__).parent;W=D/'techscope-census-research/data/rnc/research-warehouse'
S=requests.Session()
spec={
'Of468_GTD_RED_ACCESO_CN':['tecno','niv_red','tip_ten'],
'Of468_GTD_RED_ACCESO_TS':['tecno','niv_red','tip_ten'],
'Of468_Claro_RedAcceso':['tipo_tendi'],
'Of468_Claro_RedAcceso_HFC':['tecno_empl','nivel_red'],
'Of468_Entel_RedAcceso_distribucion':['tipo_red','fijacion'],
'Of468_Entel_RedAcceso_primarias':['tipo_red','fijacion'],
'Of468_VTR_RedAcceso_FTTH':['tecnologia','tipo_fibra','tipo_ruta']}
rows=[];meta=[]
for service,fields in spec.items():
 u=f'https://licancabur.subtel.gob.cl/server/rest/services/{service}/MapServer/0'
 try:
  r=S.get(u+'/query',params={'where':'1=1','returnCountOnly':'true','f':'json'},timeout=25);r.raise_for_status();n=r.json()['count']
  params={'where':'1=1','groupByFieldsForStatistics':','.join(fields),'outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
  r=S.get(u+'/query',params=params,timeout=45);r.raise_for_status();j=r.json()
  assert 'features' in j and not j.get('exceededTransferLimit')
  a=[x['attributes'] for x in j['features']];assert sum(x['n'] for x in a)==n
  rows.extend({'servicio':service,'campos_originales':'|'.join(fields),'clasificacion_original_json':json.dumps({k:x.get(k) for k in fields},ensure_ascii=False,sort_keys=True),'registros_fuente':x['n'],'periodo':'no_acreditado','fuente':u} for x in a)
  meta.append({'source':u,'fields':fields,'records':n,'groups':len(a),'sha256_response':hashlib.sha256(r.content).hexdigest(),'status':'reconciled'})
  print('FIXED',service,n,len(a),flush=True)
 except Exception as e:meta.append({'source':u,'status':'failed','error':type(e).__name__+': '+str(e)[:200]});print('FAIL',service,str(e)[:200],flush=True)
 time.sleep(.5)
assert rows
p=W/'redes_fijas_clasificacion_multidimensional.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
p.with_suffix('.metadata.json').write_bytes((json.dumps({'sources':meta,'rows':len(rows),'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'limitations':'Original aggregate technology, network role and installation classifications. Source layers may overlap; counts are not unique routes, addresses, active service, commercial availability or network capacity. No individual coordinates or identifying attributes.'},ensure_ascii=False,indent=2)+'\n').encode())
print('COMPLETE',len(rows),'SOURCE_LAYERS',sum(x['status']=='reconciled' for x in meta),'SOURCE_RECORDS_NONUNIQUE',sum(x.get('records',0) for x in meta),flush=True)
