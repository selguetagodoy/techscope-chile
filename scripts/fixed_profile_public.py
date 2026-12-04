from pathlib import Path
import requests,json,hashlib,csv,concurrent.futures
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
spec=[('Of468_Claro_RedAcceso_HFC','tecno_empl'),('Of468_Claro_RedAcceso','tipo_tendi'),('Of468_Entel_RedAcceso_distribucion','tipo_red'),('Of468_Entel_RedAcceso_primarias','tipo_red'),('Of468_GTD_RED_ACCESO_CN','tecno'),('Of468_GTD_RED_ACCESO_TS','tecno'),('Of468_VTR_RedAcceso_FTTH','tecnologia')]
def get(u,p):
 r=requests.get(u,params=p,timeout=(10,45));r.raise_for_status();j=r.json()
 if 'error' in j:raise ValueError(j['error'])
 return j,r.content
def run(x):
 name,field=x;u=f'{B}/{name}/MapServer/0'
 try:
  m,_=get(u,{'f':'json'});assert m['geometryType']=='esriGeometryPolyline'
  count=get(u+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'})[0]['count']
  key=next(f['name'] for f in m['fields'] if f['type']=='esriFieldTypeOID')
  stats=[{'statisticType':'count','onStatisticField':key,'outStatisticFieldName':'n'}]
  if any(f['name']=='st_length(shape)' for f in m['fields']):
   stats.extend([{'statisticType':'sum','onStatisticField':'st_length(shape)','outStatisticFieldName':'length_raw'},{'statisticType':'count','onStatisticField':'st_length(shape)','outStatisticFieldName':'length_n'}])
  j,raw=get(u+'/query',{'where':'1=1','groupByFieldsForStatistics':field,'outStatistics':json.dumps(stats),'returnGeometry':'false','f':'json'})
  a=[f['attributes'] for f in j['features']];assert not j.get('exceededTransferLimit') and sum(r['n'] for r in a)==count
  rows=[{'servicio':name,'campo_clasificacion':field,'valor_original':r[field],'registros':r['n'],'suma_longitud_atributo_sin_unidad_verificada':r.get('length_raw'),'registros_con_longitud':r.get('length_n'),'periodo':'no_acreditado','fuente':u} for r in a]
  print('OK',name,count,len(rows),flush=True)
  return rows,{'source':u,'source_count':count,'group_field':field,'response_sha256':hashlib.sha256(raw).hexdigest(),'native_crs':m.get('extent',{}).get('spatialReference',{}).get('wkid')}
 except Exception as e:print('FAILED',name,type(e).__name__,str(e)[:150],flush=True);return [],{'source':u,'error':str(e)[:150]}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:r=list(pool.map(run,spec))
rows=[x for a,m in r for x in a];meta=[m for a,m in r]
assert rows
p=D/'redes_fijas_perfil_publico.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
(D/'redes_fijas_perfil_publico.metadata.json').write_bytes((json.dumps({'layers':meta,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'limitations':'Counts refer to separate source layers and may overlap. Original classification values; no commercial availability. Length attributes not verified for units or CRS, never use as kilometers.'},ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('TOTAL_GROUPS',len(rows),flush=True)
