"""Raster estimates from public ArcGIS map export, with exact vector control.
Never label rendered estimates as original vector measurements."""
from pathlib import Path
import requests,json,io,hashlib,math,csv,sys,time
import numpy as np,shapely
from shapely.geometry import shape
from pyproj import Transformer
from PIL import Image
D=Path(__file__).parent;B='https://licancabur.subtel.gob.cl/server/rest/services'
OUT=D/'rendered_coverage_groups';OUT.mkdir(exist_ok=True)
T=Transformer.from_crs(4326,6933,always_xy=True).transform
geo=(D/'chile_communes.geojson').read_bytes()
comm={}
for f in json.loads(geo)['features']:
 c=str(f['properties']['commune_code']).zfill(5);g=shapely.transform(shape(f['geometry']),T,interleaved=False)
 if not g.is_valid:g=shapely.make_valid(g)
 assert g.area>0;comm[c]=g
assert len(comm)==345
def bbox(codes):
 b=np.array([comm[c].bounds for c in codes]);return [b[:,0].min(),b[:,1].min(),b[:,2].max(),b[:,3].max()]
def span(codes):
 b=bbox(codes);return max(b[2]-b[0],b[3]-b[1])
# Greedy regional groups by spatial envelope, avoid mixing continental and remote islands.
done_codes={r['codigo_comuna'] for p in OUT.glob('*.json') for r in json.loads(p.read_bytes())['rows']}
groups=[]
for reg in sorted({c[:2] for c in comm}):
 pending=sorted((c for c in comm if c[:2]==reg and c not in done_codes),key=lambda c:(comm[c].centroid.y,comm[c].centroid.x))
 while pending:
  selected=[pending.pop(0)]
  for c in list(pending):
   if span(selected+[c])<=320000:selected.append(c);pending.remove(c)
  groups.append((reg+'_'+selected[0],selected))
assert len(set(c for _,g in groups for c in g))==345-len(done_codes)
print('GROUPS',len(groups),[(k,len(g),round(span(g)/1000)) for k,g in groups],flush=True)
S=requests.Session()
ops=[('Claro','5G'),('Entel','4G'),('Movistar','4G'),('Wom','4G')]
ref={}
for r in json.loads((D/'census_original_coverage/Claro_5G_territory.json').read_bytes())['rows']:
 ref[r['codigo_comuna']]=r['cobertura_territorial_pct']
renderer={'type':'simple','symbol':{'type':'esriSFS','style':'esriSFSSolid','color':[255,0,0,255],'outline':None}}
def render(op,tech,b,n):
 u=f'{B}/{op}_{tech}_jun25_RNC/MapServer'
 layer=[{'id':0,'source':{'type':'mapLayer','mapLayerId':0},'drawingInfo':{'renderer':renderer,'transparency':0}}]
 params={'bbox':','.join(map(str,b)),'bboxSR':6933,'imageSR':6933,'size':f'{n},{n}','format':'png32','transparent':'true','dynamicLayers':json.dumps(layer),'f':'image'}
 r=S.get(u+'/export',params=params,timeout=(15,75));r.raise_for_status();a=np.asarray(Image.open(io.BytesIO(r.content)).convert('RGBA'))
 assert a.shape==(n,n,4) and set(np.unique(a[:,:,3])).issubset({0,64,128,191,255})
 assert np.all(a[:,:,0][a[:,:,3]>0]==255)
 return a[:,:,3],hashlib.sha256(r.content).hexdigest()
def group_run(key,codes):
 p=OUT/(key+'.json')
 if p.exists():return
 b=bbox(codes);side=max(b[2]-b[0],b[3]-b[1])*1.02;cx=(b[0]+b[2])/2;cy=(b[1]+b[3])/2;b=[cx-side/2,cy-side/2,cx+side/2,cy+side/2]
 n=4096 if side>80000 else 2048
 dx=side/n
 masks={}
 for c in codes:
  g=comm[c];x0,y0,x1,y1=g.bounds
  ix0=max(0,math.floor((x0-b[0])/dx));ix1=min(n,math.ceil((x1-b[0])/dx));iy0=max(0,math.floor((b[3]-y1)/dx));iy1=min(n,math.ceil((b[3]-y0)/dx))
  xs=b[0]+(np.arange(ix0,ix1)+.5)*dx;ys=b[3]-(np.arange(iy0,iy1)+.5)*dx
  mask=shapely.contains_xy(g,xs[None,:],ys[:,None]);count=int(mask.sum())
  if count==0:raise ValueError('empty mask '+c)
  err=abs(count*dx*dx/g.area-1)
  masks[c]=(iy0,iy1,ix0,ix1,mask,err)
 rows=[];images=[]
 for op,tech in ops:
  a,sha=render(op,tech,b,n);images.append({'operator':op,'technology':tech,'sha256':sha})
  for c in codes:
   iy0,iy1,ix0,ix1,mask,err=masks[c]
   pixels=a[iy0:iy1,ix0:ix1][mask]
   estimate=float(100*pixels.mean()/255)
   r={'codigo_comuna':c,'operador':op,'tecnologia':tech,'periodo_nominal':'2025-06','estimacion_superficie_pct':round(estimate,6),'pixel_m':round(dx,3),'error_relativo_area_mascara_pct':round(100*err,6),'pixel_count':len(pixels),'original_control_pct':ref[c] if op=='Claro' else None,'error_control_pp':round(estimate-ref[c],6) if op=='Claro' else None,'image_sha256':sha}
   rows.append(r)
  print('RENDER',key,op,tech,'communes',len(codes),'pixel_m',round(dx,2),flush=True)
 errors=[abs(r['error_control_pp']) for r in rows if r['operador']=='Claro']
 m={'group':key,'bbox_6933':b,'resolution':n,'boundary_sha256':hashlib.sha256(geo).hexdigest(),'images':images,'max_control_error_pp':max(errors),'rows':rows,'limitations':'Raster estimate from public rendered polygons; map-scale generalization, mask discretization and different operator geometry complexity can affect results. Control only Claro 5G; no guarantee of same error in other layers. Not original vector nor commercial coverage.'}
 temp=p.with_suffix('.tmp');temp.write_text(json.dumps(m,indent=2),encoding='utf8');temp.replace(p)
 print('GROUP_COMPLETE',key,len(codes),'max_control_error_pp',max(errors),flush=True)
# Priority: mainland groups from Santiago, Valparaiso and Tarapaca; then remaining regions.
groups.sort(key=lambda g:(-len(g[1]),g[0]))
limit=int(sys.argv[1]) if len(sys.argv)>1 else 100
pending=[x for x in groups if not (OUT/(x[0]+'.json')).exists()]
for key,codes in pending[:limit]:
 try:group_run(key,codes)
 except Exception as e:print('FAILED_GROUP',key,type(e).__name__,str(e)[:250],flush=True)
print('FINISHED',len(list(OUT.glob('*.json'))),flush=True)
