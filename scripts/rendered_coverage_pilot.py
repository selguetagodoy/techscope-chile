from pathlib import Path
import requests,json,io,hashlib,math
import numpy as np,shapely
from shapely.geometry import shape
from pyproj import Transformer
from PIL import Image
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
T=Transformer.from_crs(4326,6933,always_xy=True).transform
comm={str(f['properties']['commune_code']).zfill(5):shapely.transform(shape(f['geometry']),T,interleaved=False) for f in json.loads((D/'chile_communes.geojson').read_bytes())['features']}
S=requests.Session()
out=[]
for op,tech in [('Claro','5G'),('Entel','4G'),('Movistar','4G'),('Wom','4G')]:
 for c in ['13101','05101','01403']:
  g=comm[c]
  if not g.is_valid:g=shapely.make_valid(g)
  xmin,ymin,xmax,ymax=g.bounds
  side=max(xmax-xmin,ymax-ymin)*1.02;cx=(xmin+xmax)/2;cy=(ymin+ymax)/2
  bbox=[cx-side/2,cy-side/2,cx+side/2,cy+side/2]
  for n in (512,1024):
   try:
    p={'bbox':','.join(map(str,bbox)),'bboxSR':6933,'imageSR':6933,'size':f'{n},{n}','format':'png32','transparent':'true','layers':'show:0','f':'image'}
    r=S.get(f'{B}/{op}_{tech}_jun25_RNC/MapServer/export',params=p,timeout=(10,35));r.raise_for_status()
    im=np.asarray(Image.open(io.BytesIO(r.content)).convert('RGBA'));assert im.shape==(n,n,4)
    dx=side/n
    xs=bbox[0]+(np.arange(n)+.5)*dx;ys=bbox[3]-(np.arange(n)+.5)*dx
    mask=shapely.contains_xy(g,xs[None,:],ys[:,None]);assert mask.sum()>0
    alpha=im[:,:,3]
    # Exclude partially transparent edge pixels only in sensitivity variant; default counts visible pixels.
    estimates=[float(100*((alpha>t)&mask).sum()/mask.sum()) for t in (0,64,100)]
    row={'operator':op,'technology':tech,'codigo_comuna':c,'pixels':n,'pixel_m':dx,'pct_alpha_gt0':estimates[0],'pct_alpha_gt64':estimates[1],'pct_alpha_gt100':estimates[2],'alpha_values':np.unique(alpha).tolist(),'image_sha256':hashlib.sha256(r.content).hexdigest()}
    if op=='Claro':
     ref=json.loads((D/'census_original_coverage/Claro_5G_territory.json').read_bytes())
     row['original_pct']=next(x['cobertura_territorial_pct'] for x in ref['rows'] if x['codigo_comuna']==c)
    out.append(row);print('TEST',json.dumps(row)[:1000],flush=True)
   except Exception as e:print('FAIL',op,c,n,type(e).__name__,str(e)[:100],flush=True)
(D/'rendered_coverage_sensitivity.json').write_text(json.dumps(out,indent=2),encoding='utf8')
