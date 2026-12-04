from pathlib import Path
D=Path(__file__).parent;p=D/'decode_pbf_coverage_fast.py';s=p.read_text(encoding='utf8')
a=" native_area=float(shapely.area(polys).sum())"
b=""" native_area=float(shapely.area(polys).sum())
 # Source attribute uses Web Mercator for the verified control; compare without equating it to terrestrial area.
 projected_mercator=shapely.transform(polys,Transformer.from_crs(32719,3857,always_xy=True).transform,interleaved=False)
 mercator_area=float(shapely.area(projected_mercator).sum());del projected_mercator
 source_area=next((x for x in json.loads((D/'pbf_source_area_control.json').read_bytes()) if path.name.startswith(x['operator']+'_'+x['technology']+'_')),None)
 assert source_area is not None
 relative_error=abs(mercator_area-source_area['reported_area'])/source_area['reported_area']
 print('SOURCE_AREA_CONTROL',path.name,mercator_area,source_area['reported_area'],relative_error,flush=True)
 assert relative_error<.0001,('source area mismatch',relative_error)"""
assert a in s;s=s.replace(a,b)
s=s.replace("'native_area_m2':native_area}","'native_area_m2':native_area,'source_reported_area':source_area['reported_area'],'area_projected_3857_m2':mercator_area,'source_area_relative_error':relative_error,'source_area_response_sha256':source_area['response_sha256']}")
p.write_bytes(s.encode('utf8'))
print('Added source area control')
