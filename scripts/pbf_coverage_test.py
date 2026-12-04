from pathlib import Path
import requests,json,hashlib
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
for op,tech in [('Claro','5G'),('Entel','4G'),('Movistar','4G'),('Wom','4G')]:
 u=f'{B}/{op}_{tech}_jun25_RNC/MapServer/0'
 try:
  m=requests.get(u,params={'f':'json'},timeout=20).json()
  ids=requests.get(u+'/query',params={'where':'1=1','returnIdsOnly':'true','f':'json'},timeout=20).json()['objectIds']
  key=next(f['name'] for f in m['fields'] if f['type']=='esriFieldTypeOID')
  assert len(ids)==1 and 'PBF' in m['supportedQueryFormats']
  r=requests.get(u+'/query',params={'objectIds':ids[0],'outFields':key,'returnGeometry':'true','f':'pbf'},timeout=(15,90));r.raise_for_status()
  raw=r.content
  if raw[:1] in (b'{',b'['):print('SERVER_ERROR',op,tech,raw[:250],flush=True);continue
  p=D/f'{op}_{tech}_native_response.pbf';p.write_bytes(raw)
  print('PBF_RESPONSE',op,tech,len(raw),r.headers.get('Content-Type'),hashlib.sha256(raw).hexdigest(),flush=True)
 except Exception as e:print('FAIL',op,tech,type(e).__name__,str(e)[:180],flush=True)
