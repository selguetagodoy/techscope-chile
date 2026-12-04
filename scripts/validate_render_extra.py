"""Independent positive-coverage control for rendered regional groups."""
from pathlib import Path
import requests,json,io,hashlib,math,csv,time
import numpy as np,shapely
from shapely.geometry import shape
from pyproj import Transformer
from PIL import Image
D=Path(__file__).parent;B='https://licancabur.subtel.gob.cl/server/rest/services'
src=D/'rendered_coverage_groups';out=D/'rendered_extra_controls';out.mkdir(exist_ok=True)
T=Transformer.from_crs(4326,6933,always_xy=True).transform
geo=(D/'chile_communes.geojson').read_bytes()
comm={}
for f in json.loads(geo)['features']:
 c=str(f['properties']['commune_code']).zfill(5);g=shapely.transform(shape(f['geometry']),T,interleaved=False)
 if not g.is_valid:g=shapely.make_valid(g)
 comm[c]=g
refs={}
for op,t in [('Claro','4G'),('Entel','5G'),('Movistar','5G'),('Wom','5G')]:
 j=json.loads((D/'census_original_coverage'/f'{op}_{t}_territory.json').read_bytes())
 refs[op,t]={r['codigo_comuna']:r['cobertura_territorial_pct'] for r in j['rows']}
S=requests.Session()
renderer={'type':'simple','symbol':{'type':'esriSFS','style':'esriSFSSolid','color':[255,0,0,255],'outline':None}}
for p in sorted(src.glob('*.json')):
 target=out/p.name
 if target.exists():continue
 g=json.loads(p.read_bytes());control=[r for r in g['rows'] if r['operador']=='Claro'];codes=[r['codigo_comuna'] for r in control]
 # Prefer a layer with substantial positive and partial reference cover.
 op,t=max(refs,key=lambda k:(sum(.1<refs[k][c]<99.9 for c in codes),sum(refs[k][c] or 0 for c in codes)))
 vals=refs[op,t]
 b=g['bbox_6933'];n=g['resolution'];dx=(b[2]-b[0])/n
 if max(vals[c] for c in codes)<.1:
  target.write_text(json.dumps({'group':g['group'],'status':'no_positive_reference','rows':[]},indent=2),encoding='utf8')
  continue
 try:
  layer=[{'id':0,'source':{'type':'mapLayer','mapLayerId':0},'drawingInfo':{'renderer':renderer,'transparency':0}}]
  params={'bbox':','.join(map(str,b)),'bboxSR':6933,'imageSR':6933,'size':f'{n},{n}','format':'png32','transparent':'true','dynamicLayers':json.dumps(layer),'f':'image'}
  u=f'{B}/{op}_{t}_jun25_RNC/MapServer/export'
  r=S.get(u,params=params,timeout=(15,75));r.raise_for_status();a=np.asarray(Image.open(io.BytesIO(r.content)).convert('RGBA'))
  assert a.shape==(n,n,4) and set(np.unique(a[:,:,3])).issubset({0,64,128,191,255})
  rows=[]
  for c in codes:
   q=comm[c];x0,y0,x1,y1=q.bounds
   ix0=max(0,math.floor((x0-b[0])/dx));ix1=min(n,math.ceil((x1-b[0])/dx));iy0=max(0,math.floor((b[3]-y1)/dx));iy1=min(n,math.ceil((b[3]-y0)/dx))
   xs=b[0]+(np.arange(ix0,ix1)+.5)*dx;ys=b[3]-(np.arange(iy0,iy1)+.5)*dx
   mask=shapely.contains_xy(q,xs[None,:],ys[:,None]);assert mask.sum()>0
   est=float(100*a[iy0:iy1,ix0:ix1,3][mask].mean()/255)
   rows.append({'codigo_comuna':c,'group':g['group'],'operador_control':op,'tecnologia_control':t,'vector_pct':vals[c],'raster_pct':round(est,6),'error_pp':round(est-vals[c],6),'pixel_m':round(dx,3)})
  m={'group':g['group'],'status':'complete','source':u,'image_sha256':hashlib.sha256(r.content).hexdigest(),'max_error_pp':max(abs(x['error_pp']) for x in rows),'rows':rows}
  tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(m,indent=2),encoding='utf8');tmp.replace(target)
  print('EXTRA_CONTROL',g['group'],op,t,len(rows),'max_error',m['max_error_pp'],flush=True)
 except Exception as e:print('FAIL',g['group'],str(e)[:180],flush=True)
 time.sleep(.2)
print('DONE',len(list(out.glob('*.json'))),flush=True)
