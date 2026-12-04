import requests,json,hashlib,time
from pathlib import Path
D=Path(__file__).parent
S=requests.Session()
S.headers['User-Agent']='TechScope-Chile public research'
B='https://licancabur.subtel.gob.cl/server/rest/services'
for op in ('Entel','Movistar','Wom'):
    path=D/f'{op}_4G_jun25_RNC.geojson'
    if path.exists():continue
    u=f'{B}/{op}_4G_jun25_RNC/FeatureServer/0'
    try:
        m=S.get(u,params={'f':'json'},timeout=25);m.raise_for_status();md=m.json()
        print('META',op,md.get('geometryType'),md.get('capabilities'),md.get('supportedQueryFormats'),flush=True)
        r=S.get(u+'/query',params={'where':'1=1','outFields':'objectid','returnGeometry':'true','outSR':4326,'f':'geojson'},timeout=(15,180),stream=True)
        print('QUERY',op,r.status_code,r.headers.get('content-type'),flush=True)
        r.raise_for_status()
        tmp=path.with_suffix('.tmp')
        with tmp.open('wb') as f:
            for chunk in r.iter_content(1024*1024):f.write(chunk)
        raw=tmp.read_bytes();j=json.loads(raw)
        assert j.get('type')=='FeatureCollection' and len(j['features'])==1 and j['features'][0]['geometry']['type'] in ('Polygon','MultiPolygon')
        tmp.replace(path)
        print('SAVED',op,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
    except Exception as e:print('FAILED',op,type(e).__name__,str(e)[:250],flush=True)
