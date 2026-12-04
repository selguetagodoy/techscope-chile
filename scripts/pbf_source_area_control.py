from pathlib import Path
import requests,json,hashlib
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
a=[]
for op,t in [('Claro','5G'),('Entel','4G'),('Movistar','4G'),('Wom','4G')]:
 u=f'{B}/{op}_{t}_jun25_RNC/MapServer/0'
 try:
  r=requests.get(u,params={'f':'json'},timeout=20);r.raise_for_status();m=r.json()
  fields=[x['name'] for x in m['fields']]
  oid=next(x['name'] for x in m['fields'] if x['type']=='esriFieldTypeOID')
  area=[x for x in fields if x.lower() in ('st_area(shape)','shape_area','shape__area','shape.area')]
  if not area:print('NO_AREA',op,fields,flush=True);continue
  q=requests.get(u+'/query',params={'where':'1=1','outFields':oid+','+area[0],'returnGeometry':'false','f':'json'},timeout=25)
  q.raise_for_status();j=q.json();assert len(j['features'])==1 and not j.get('exceededTransferLimit')
  v=j['features'][0]['attributes'];entry={'operator':op,'technology':t,'source':u,'native_crs':m['extent']['spatialReference']['wkid'],'area_field':area[0],'reported_area':v[area[0]],'source_objectid':v[oid],'response_sha256':hashlib.sha256(q.content).hexdigest(),'status':'area_attribute_obtained_units_need_verification'}
  a.append(entry);print(json.dumps(entry),flush=True)
 except Exception as e:print('FAIL',op,type(e).__name__,str(e)[:160],flush=True)
(D/'pbf_source_area_control.json').write_text(json.dumps(a,indent=2),encoding='utf8')
