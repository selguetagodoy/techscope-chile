from pathlib import Path
import requests,json,math,time,hashlib,csv,sys
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from shapely.geometry import shape
from shapely import make_valid,STRtree,union_all
from shapely.ops import transform
from pyproj import Transformer
D=Path(__file__).parent
S=requests.Session();S.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504])))
INE='https://services5.arcgis.com/hUyD8u3TeZLKPe4T/ArcGIS/rest/services/Censo2024_v2/FeatureServer/5/query'
SUB='https://licancabur.subtel.gob.cl/server/rest/services'
T=Transformer.from_crs(4326,6933,always_xy=True).transform
OPS=('Claro','Entel','Movistar','Wom')
TECH=('4G','5G')
# Regional capitals + remote communes and previous pilots; an explicit non-random sample.
CODES=['15101','01101','02101','03101','04101','05101','13101','06101','07101','16101','08101','09101','14101','10101','11101','12101','01403','01405','05201','02203','15201','08314','13203','11303']
def get(u,p):
 r=S.get(u,params=p,timeout=(15,180));r.raise_for_status();j=r.json()
 if 'error' in j:raise ValueError(j['error'])
 return j,r.content
def parts(g):
 if g.is_empty:return
 if g.geom_type=='Polygon':yield g
 elif hasattr(g,'geoms'):
  for x in g.geoms:yield from parts(x)
def valid(g):
 g=transform(T,g)
 return union_all(list(parts(g if g.is_valid else make_valid(g))))
def weight(x):
 return float(x) if isinstance(x,(int,float)) and math.isfinite(x) and x>=0 else None
def census(c):
 cache=D/'census_cache';cache.mkdir(exist_ok=True)
 path=cache/(c+'.geojson')
 where=f'CUT={int(c)} AND MZ_BASE_CENSO=1'
 ids=get(INE,{'where':where,'returnIdsOnly':'true','f':'json'})[0].get('objectIds') or []
 assert len(set(ids))==len(ids)
 if path.exists():
  f=json.loads(path.read_bytes())['features']
 else:
  f=[]
  for start in range(0,len(ids),500):
   n=min(500,len(ids)-start)
   j,_=get(INE,{'where':where,'outFields':'OBJECTID,CUT,MANZENT,n_per,n_vp','returnGeometry':'true','outSR':4326,'orderByFields':'OBJECTID ASC','resultOffset':start,'resultRecordCount':n,'f':'geojson'})
   assert len(j['features'])==n,(c,start,len(j['features']),n)
   f+=j['features']
  assert {x['properties']['OBJECTID'] for x in f}==set(ids)
  path.write_text(json.dumps({'type':'FeatureCollection','features':f},separators=(',',':')),encoding='utf8')
 assert len(f)==len(ids) and {x['properties']['OBJECTID'] for x in f}==set(ids)
 keys=set();rows=[]
 for x in f:
  p=x['properties'];assert int(p['CUT'])==int(c) and p['MANZENT'] not in keys and p['MANZENT'] is not None
  keys.add(p['MANZENT']);g=valid(shape(x['geometry']))
  assert g.area>0
  rows.append((g,weight(p['n_per']),weight(p['n_vp'])))
 return rows
def get_layer(op,t):
 p=D/f'{op}_{t}_jun25_RNC_simplified_001deg.geojson'
 if not p.exists():
  j,raw=get(f'{SUB}/{op}_{t}_jun25_RNC/MapServer/0/query',{'where':'1=1','outFields':'objectid','returnGeometry':'true','outSR':4326,'maxAllowableOffset':0.001,'f':'geojson'})
  assert j['type']=='FeatureCollection' and len(j['features'])==1
  p.write_bytes(raw)
 raw=p.read_bytes();j=json.loads(raw)
 assert len(j['features'])==1
 polygons=[]
 for g in parts(shape(j['features'][0]['geometry'])):polygons.extend(parts(valid(g)))
 assert polygons
 return polygons,STRtree(polygons),hashlib.sha256(raw).hexdigest()
def result(rows,poly,tree):
 totals=[sum(r[i] or 0 for r in rows) for i in (1,2)]
 a=[0.,0.];p=[0.,0.];lo=[0.,0.];hi=[0.,0.]
 for g,n,v in rows:
  intersections=[poly[int(i)].intersection(g) for i in tree.query(g,predicate='intersects')]
  if not intersections:continue
  cover=union_all(intersections);frac=cover.area/g.area
  assert -1e-9<=frac<=1+1e-8
  frac=min(1,max(0,frac));inside=cover.covers(g.representative_point())
  for i,w in enumerate((n,v)):
   if w is None:continue
   a[i]+=w*frac;p[i]+=w*inside;lo[i]+=w*(frac>=1-1e-8);hi[i]+=w*(frac>0)
 out={}
 for i,k in enumerate(('poblacion','viviendas_particulares')):
  out[k+'_tabulada']=totals[i]
  out[k+'_sin_dato_unidades']=sum(r[i+1] is None for r in rows)
  for label,values in [('estimacion_area_pct',a),('punto_interior_pct',p),('escenario_inferior_pct',lo),('escenario_superior_pct',hi)]:
   out[k+'_'+label]=round(100*values[i]/totals[i],6) if totals[i] else None
 return out
def main():
 with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:control={r['codigo_comuna']:r for r in csv.DictReader(f)}
 out=D/'census_multioperator';out.mkdir(exist_ok=True)
 # Cache per commune; never publish these local geometries.
 for c in (sys.argv[1:] or CODES):
  try:
   rows=census(c)
   assert len(rows)==int(control[c]['unidades_tabuladas'])
   assert sum(r[1] or 0 for r in rows)==int(control[c]['poblacion_tabulada'])
   assert sum(r[2] or 0 for r in rows)==int(control[c]['viviendas_tabuladas'])
   print('CENSUS',c,len(rows),flush=True)
  except Exception as e:print('CENSUS_FAILED',c,type(e).__name__,str(e)[:200],flush=True)
 # Process one operator layer at a time to constrain RAM.
 for op in OPS:
  for t in TECH:
   try:
    poly,tree,sha=get_layer(op,t)
    print('LAYER',op,t,len(poly),flush=True)
    for c in (sys.argv[1:] or CODES):
     dest=out/f'{c}_{op}_{t}.json'
     if dest.exists():continue
     try:
      rows=census(c)
      assert len(rows)==int(control[c]['unidades_tabuladas'])
      assert sum(r[1] or 0 for r in rows)==int(control[c]['poblacion_tabulada'])
      assert sum(r[2] or 0 for r in rows)==int(control[c]['viviendas_tabuladas'])
      r={'codigo_comuna':c,'operador':op,'tecnologia':t,'periodo_nominal':'2025-06','unidades_tabuladas':len(rows),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine']),'source_sha256':sha,'estado':'piloto_simplificado_no_representativo',**result(rows,poly,tree)}
      dest.write_text(json.dumps(r,indent=2),encoding='utf8');print('RESULT',c,op,t,r['poblacion_estimacion_area_pct'],flush=True)
     except Exception as e:print('FAILED',c,op,t,type(e).__name__,str(e)[:200],flush=True)
    del poly,tree
   except Exception as e:print('LAYER_FAILED',op,t,type(e).__name__,str(e)[:200],flush=True)
if __name__=='__main__':main()
