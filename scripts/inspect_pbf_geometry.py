from pathlib import Path
from FeatureCollection_pb2 import FeatureCollectionPBuffer
import json,hashlib
D=Path(__file__).parent
for p in sorted(D.glob('*_native_response.pbf')):
 a=FeatureCollectionPBuffer();a.ParseFromString(p.read_bytes());f=a.queryResult.featureResult
 assert a.queryResult.WhichOneof('Results')=='featureResult' and len(f.features)==1 and not f.exceededTransferLimit and f.geometryType==3 and not f.hasZ and not f.hasM
 g=f.features[0].geometry
 assert sum(g.lengths)*2==len(g.coords)
 print(p.name,'version',a.version,'wkid',f.spatialReference.wkid,'scale',f.transform.scale.xScale,f.transform.scale.yScale,'origin',f.transform.quantizeOriginPostion,'rings',len(g.lengths),'vertices',sum(g.lengths),'attribute',str(f.features[0].attributes)[:200],flush=True)
