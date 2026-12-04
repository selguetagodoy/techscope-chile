"""Decode public ArcGIS PBF polygon responses and calculate communal areas.
PBF is quantized source geometry, explicitly not the original GeoJSON representation."""
from pathlib import Path
import csv,json,hashlib,gc,sys
import numpy as np,shapely
from shapely.geometry import shape
from shapely import STRtree,union_all,GeometryType
from pyproj import Transformer
from FeatureCollection_pb2 import FeatureCollectionPBuffer
D=Path(__file__).parent;out=D/'pbf_coverage_fast';out.mkdir(exist_ok=True)
boundary=D/'chile_communes.geojson';raw=boundary.read_bytes()
T=Transformer.from_crs(4326,6933,always_xy=True).transform
def parts(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for p in g.geoms:yield from parts(p)
def project_boundary(g):
 a=shapely.transform(np.array(list(parts(g)),dtype=object),T,interleaved=False)
 bad=~shapely.is_valid(a)
 if bad.any():a=np.concatenate((a[~bad],np.array([p for x in shapely.make_valid(a[bad]) for p in parts(x)],dtype=object)))
 return union_all(a)
comm={str(f['properties']['commune_code']).zfill(5):project_boundary(shape(f['geometry'])) for f in json.loads(raw)['features']}
assert len(comm)==345
boundary_sha=hashlib.sha256(raw).hexdigest()
def read_pbf(path):
 raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
 a=FeatureCollectionPBuffer();a.ParseFromString(raw);del raw
 f=a.queryResult.featureResult
 assert a.queryResult.WhichOneof('Results')=='featureResult' and len(f.features)==1 and not f.exceededTransferLimit and f.geometryType==3 and not f.hasZ and not f.hasM
 assert f.spatialReference.wkid==32719 and f.transform.quantizeOriginPostion in (0,1)
 t=f.transform;g=f.features[0].geometry;assert sum(g.lengths)*2==len(g.coords)
 n=len(g.coords);lengths=np.fromiter(g.lengths,dtype=np.int64,count=len(g.lengths))
 # Reconstruct integer delta coordinates with a reset at the start of each ring.
 delta=np.fromiter(g.coords,dtype=np.int64,count=n).reshape(-1,2)
 starts=np.r_[0,np.cumsum(lengths)]
 print('DECODED',path.name,len(lengths),len(delta),flush=True)
 scale=(t.scale.xScale,t.scale.yScale);translation=(t.translate.xTranslate,t.translate.yTranslate)
 origin=t.quantizeOriginPostion
 assert 0<scale[0]<=.001 and 0<scale[1]<=.001
 attrs=[str(v) for v in f.features[0].attributes]
 version=a.version
 del a,f,g,t
 gc.collect()
 np.cumsum(delta,axis=0,out=delta)
 prior=np.zeros((len(lengths),2),dtype=np.int64)
 prior[1:]=delta[starts[1:-1]-1]
 # Per-ring reset avoids allocating a full repeated offset array.
 for i in range(len(lengths)):
  delta[starts[i]:starts[i+1]]-=prior[i]
 coords=np.empty(delta.shape,dtype=np.float64)
 coords[:,0]=delta[:,0]*scale[0]+translation[0]
 coords[:,1]=delta[:,1]*scale[1]*(1 if origin==1 else -1)+translation[1]
 del delta,prior;gc.collect()
 assert np.all(lengths>=4)
 assert np.allclose(coords[starts[:-1]],coords[starts[1:]-1],rtol=0,atol=.001)
 # Native orientation is used for ArcGIS shells (clockwise) and holes (counterclockwise).
 single=shapely.from_ragged_array(GeometryType.POLYGON,coords,(starts,np.arange(len(lengths)+1,dtype=np.int64)))
 orientation=shapely.is_ccw(shapely.get_exterior_ring(single))
 shell_ids=np.where(~orientation)[0];hole_ids=np.where(orientation)[0]
 assert len(shell_ids)>0
 print('RINGS',len(shell_ids),len(hole_ids),'native_bbox',tuple(shapely.total_bounds(single)),flush=True)
 shells=single[shell_ids];holes=single[hole_ids]
 tree=STRtree(shells);assigned={}
 if len(holes):
  # A ring's interior point may intersect a nested island. Require whole-hole coverage by its shell.
  # Evaluate exact coverage with prepared shells; no giant predicate query over all rings.
  areas=shapely.area(shells);shapely.prepare(shells)
  # First test preceding shell (usual Esri ring order); still verify all smaller bbox candidates.
  for start in range(0,len(holes),2000):
   stop=min(start+2000,len(holes));hs=holes[start:stop]
   candidates=tree.query(hs)
   if len(candidates[0]):
    ii,jj=candidates
    keep=shapely.covers(shells[jj],hs[ii])
    ii=ii[keep];jj=jj[keep]
    for hi,si in zip(ii,jj):
     hi=int(hi)+start;si=int(si)
     if hi not in assigned or areas[si]<areas[assigned[hi]]:assigned[hi]=si
   if start%20000==0:print('HOLES',stop,len(holes),len(assigned),flush=True)
  assert len(assigned)==len(holes),('unmatched holes',len(holes)-len(assigned))
  shapely.destroy_prepared(shells)
 per_shell={}
 for hi,si in assigned.items():per_shell.setdefault(si,[]).append(int(hole_ids[hi]))
 # Construct only the necessary polygon geometries with their associated holes.
 polys=shells.copy()
 for si,hids in per_shell.items():
  shell=coords[starts[shell_ids[si]]:starts[shell_ids[si]+1]]
  h=[coords[starts[i]:starts[i+1]] for i in hids]
  polys[si]=shapely.Polygon(shell,h)
 del coords,single,shells,holes,tree,assigned,per_shell;gc.collect()
 native_area=float(shapely.area(polys).sum())
 # Source attribute uses Web Mercator for the verified control; compare without equating it to terrestrial area.
 projected_mercator=shapely.transform(polys,Transformer.from_crs(32719,3857,always_xy=True).transform,interleaved=False)
 mercator_area=float(shapely.area(projected_mercator).sum());del projected_mercator
 source_area=next((x for x in json.loads((D/'pbf_source_area_control.json').read_bytes()) if path.name.startswith(x['operator']+'_'+x['technology']+'_')),None)
 assert source_area is not None
 relative_error=abs(mercator_area-source_area['reported_area'])/source_area['reported_area']
 print('SOURCE_AREA_CONTROL',path.name,mercator_area,source_area['reported_area'],relative_error,flush=True)
 assert relative_error<.0001,('source area mismatch',relative_error)
 bad=~shapely.is_valid(polys)
 print('INVALID_NATIVE',int(bad.sum()),'native_area_m2',native_area,flush=True)
 if bad.any():
  polys=np.concatenate((polys[~bad],np.array([p for x in shapely.make_valid(polys[bad]) for p in parts(x)],dtype=object)))
 project=Transformer.from_crs(32719,6933,always_xy=True).transform
 polys=shapely.transform(polys,project,interleaved=False)
 bad=~shapely.is_valid(polys)
 if bad.any():polys=np.concatenate((polys[~bad],np.array([p for x in shapely.make_valid(polys[bad]) for p in parts(x)],dtype=object)))
 polys=polys[~shapely.is_empty(polys)]
 return polys,{'pbf_sha256':digest,'version_field':version,'native_crs':32719,'scale_m':scale,'translate':translation,'origin':origin,'rings':len(lengths),'vertices':int(sum(lengths)),'shells':len(shell_ids),'holes':len(hole_ids),'attributes':attrs,'native_area_m2':native_area,'source_reported_area':source_area['reported_area'],'area_projected_3857_m2':mercator_area,'source_area_relative_error':relative_error,'source_area_response_sha256':source_area['response_sha256']}
def run(op,tech):
 path=D/f'{op}_{tech}_native_response.pbf';p=out/f'{op}_{tech}_pbf_comunal.csv';md=p.with_suffix('.metadata.json')
 if p.exists() and md.exists():return
 polys,m=read_pbf(path);tree=STRtree(polys);rows=[]
 for c,g in sorted(comm.items()):
  idx=tree.query(g,predicate='intersects')
  ar=union_all(shapely.intersection(polys[idx],g)).area if len(idx) else 0.
  v=ar/g.area*100
  assert -1e-7<=v<=100+1e-6
  rows.append({'codigo_comuna':c,'operador':op,'tecnologia':tech,'periodo_nominal':'2025-06','superficie_comunal_km2':round(g.area/1e6,6),'superficie_cubierta_km2':round(ar/1e6,6),'cobertura_territorial_pct':round(min(100,max(0,v)),6),'metodo':'vector_pbf_cuantizado','estado':'geometria_vectorial_cuantizada'})
  if len(rows)%100==0:print('COMMUNES',op,tech,len(rows),flush=True)
 if op=='Claro' and tech=='5G':
  ref=json.loads((D/'census_original_coverage/Claro_5G_territory.json').read_bytes())
  ref={r['codigo_comuna']:r['cobertura_territorial_pct'] for r in ref['rows']}
  errors=[abs(r['cobertura_territorial_pct']-ref[r['codigo_comuna']]) for r in rows]
  m.update(control_max_error_pp=max(errors),control_mean_abs_error_pp=float(np.mean(errors)))
  print('CONTROL',m['control_max_error_pp'],m['control_mean_abs_error_pp'],flush=True)
  assert max(errors)<=.01
 rows.append({'codigo_comuna':'12202','operador':op,'tecnologia':tech,'periodo_nominal':'2025-06','superficie_comunal_km2':None,'superficie_cubierta_km2':None,'cobertura_territorial_pct':None,'metodo':'sin_dato','estado':'sin_geometria'})
 with p.with_suffix('.tmp').open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 p.with_suffix('.tmp').replace(p)
 m.update(source=f'https://licancabur.subtel.gob.cl/server/rest/services/{op}_{tech}_jun25_RNC/MapServer/0',boundary_sha256=boundary_sha,projection=6933,rows=346,csv_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),limitations='Public binary response with declared quantization, decoded and polygon topology reconstructed. No requested simplification; PBF may still differ from original vector response. Not commercial coverage.')
 md.write_text(json.dumps(m,indent=2,default=lambda x:x.item()),encoding='utf8')
 print('DONE',op,tech,346,flush=True)
 del polys,tree;gc.collect()
run('Claro','5G')
if len(sys.argv)>1 and sys.argv[1]=='all':
 for op in ('Entel','Movistar','Wom'):
  try:run(op,'4G')
  except Exception as e:print('FAILED',op,type(e).__name__,str(e)[:200],flush=True)
