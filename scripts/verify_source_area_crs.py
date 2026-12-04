from pathlib import Path
import json,shapely,numpy as np
from shapely.geometry import shape
from pyproj import Transformer
D=Path(__file__).parent
a=json.loads((D/'pbf_source_area_control.json').read_bytes())
r=next(x for x in a if x['operator']=='Claro')
g=shape(json.loads((D/'Claro_5G_jun25_RNC.geojson').read_bytes())['features'][0]['geometry'])
parts=list(g.geoms) if hasattr(g,'geoms') else [g]
for sr in (32719,3857,6933):
 t=Transformer.from_crs(4326,sr,always_xy=True).transform
 p=shapely.transform(np.array(parts,dtype=object),t,interleaved=False)
 v=float(shapely.area(p).sum())
 print('AREA_CONTROL',sr,v,'relative_error',abs(v-r['reported_area'])/r['reported_area'],flush=True)
