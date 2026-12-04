"""Test documented ArcGIS query formats against public coverage layers."""
from pathlib import Path
import requests,json,hashlib,math
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
S=requests.Session();S.headers['User-Agent']='TechScope-Chile public research'
out=[]
for op in ('Entel','Movistar','Wom'):
 u=f'{B}/{op}_4G_jun25_RNC/MapServer/0'
 try:
  r=S.get(u,params={'f':'json'},timeout=20);r.raise_for_status();m=r.json()
  assert 'Query' in m.get('capabilities','') and m['geometryType']=='esriGeometryPolygon'
  ids=S.get(u+'/query',params={'where':'1=1','returnIdsOnly':'true','f':'json'},timeout=20).json()['objectIds']
  assert len(ids)==1
  entry={'operator':op,'url':u,'native_crs':m.get('extent',{}).get('spatialReference'),'supported_formats':m.get('supportedQueryFormats'),'source_ids':len(ids),'metadata_sha256':hashlib.sha256(r.content).hexdigest()}
  # Request native Esri JSON rather than server-side WGS84 reprojection and GeoJSON conversion.
  p=D/f'{op}_4G_jun25_RNC_native.esrijson';tmp=p.with_suffix('.tmp')
  try:
   with S.get(u+'/query',params={'objectIds':str(ids[0]),'outFields':m.get('objectIdField','objectid'),'returnGeometry':'true','f':'json'},timeout=(15,65),stream=True) as q:
    entry['http_status']=q.status_code;q.raise_for_status()
    with tmp.open('wb') as f:
     for chunk in q.iter_content(1024*1024):f.write(chunk)
   j=json.loads(tmp.read_bytes())
   assert 'error' not in j and len(j['features'])==1 and j['features'][0]['geometry']['rings']
   tmp.replace(p);entry.update(status='original_native_recovered',bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),rings=len(j['features'][0]['geometry']['rings']))
  except Exception as e:
   if tmp.exists():tmp.unlink()
   entry.update(status='pending',error=type(e).__name__+': '+str(e)[:200])
  out.append(entry);print(json.dumps(entry),flush=True)
 except Exception as e:
  out.append({'operator':op,'url':u,'status':'pending','error':type(e).__name__+': '+str(e)[:180]});print('FAILED',op,str(e)[:180],flush=True)
(D/'native_4g_recovery_audit.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
