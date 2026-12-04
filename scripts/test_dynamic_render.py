from pathlib import Path
import requests,json,io,hashlib
import numpy as np,shapely
from shapely.geometry import shape
from pyproj import Transformer
from PIL import Image
D=Path(__file__).parent;B='https://licancabur.subtel.gob.cl/server/rest/services'
T=Transformer.from_crs(4326,6933,always_xy=True).transform
comm={str(f['properties']['commune_code']).zfill(5):shapely.transform(shape(f['geometry']),T,interleaved=False) for f in json.loads((D/'chile_communes.geojson').read_bytes())['features']}
S=requests.Session()
for op,tech in [('Claro','5G'),('Entel','4G'),('Movistar','4G'),('Wom','4G')]:
 u=f'{B}/{op}_{tech}_jun25_RNC/MapServer';m=S.get(u,params={'f':'json'},timeout=20).json()
 print('DYNAMIC',op,tech,m.get('supportsDynamicLayers'),flush=True)
 if not m.get('supportsDynamicLayers'):continue
 g=comm['13101'];xmin,ymin,xmax,ymax=g.bounds;side=max(xmax-xmin,ymax-ymin)*1.02;cx=(xmin+xmax)/2;cy=(ymin+ymax)/2;b=[cx-side/2,cy-side/2,cx+side/2,cy+side/2];n=1024
 renderer={'type':'simple','symbol':{'type':'esriSFS','style':'esriSFSSolid','color':[255,0,0,255],'outline':None}}
 layer=[{'id':0,'source':{'type':'mapLayer','mapLayerId':0},'drawingInfo':{'renderer':renderer,'transparency':0}}]
 p={'bbox':','.join(map(str,b)),'bboxSR':6933,'imageSR':6933,'size':f'{n},{n}','format':'png32','transparent':'true','dynamicLayers':json.dumps(layer),'f':'image'}
 try:
  r=S.get(u+'/export',params=p,timeout=30);r.raise_for_status();im=np.asarray(Image.open(io.BytesIO(r.content)).convert('RGBA'))
  dx=side/n;mask=shapely.contains_xy(g,b[0]+(np.arange(n)+.5)[None,:]*dx,b[3]-(np.arange(n)+.5)[:,None]*dx)
  a=im[:,:,3];print('RESULT',op,tech,'alpha',np.unique(a).tolist(),'pct_weighted',float(100*a[mask].mean()/255),'sha',hashlib.sha256(r.content).hexdigest(),flush=True)
 except Exception as e:print('FAIL',op,str(e)[:200],flush=True)
