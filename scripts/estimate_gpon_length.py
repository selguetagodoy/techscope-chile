from pathlib import Path
import json,csv,math,hashlib,statistics
from shapely.geometry import shape
D=Path(__file__).parent;R=D/'techscope-census-research'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(path,rows):
 with path.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
base=read(R/'data/rnc/rnc-fixed/infraco_registros_gpon_comunal.csv')
a=json.loads((D/'infraco_length_groups.json').read_bytes())
groups={(x['f_regi_n'],x['f_comuna'],x['f_tecnologi']):x for x in a}
assert len(groups)==len(base)==99
geo=D/'chile_communes.geojson';j=json.loads(geo.read_bytes())
geoms={str(x['properties']['commune_code']).zfill(5):shape(x['geometry']) for x in j['features']}
audit=json.loads((D/'infraco_length_audit.json').read_bytes())
assert audit['sample_count']==100 and audit['max_relative_difference_3857']<1e-5
e2=0.00669437999014
def factors(lat):
 p=math.radians(lat);d=1-e2*math.sin(p)**2
 return math.cos(p)/math.sqrt(d),(1-e2)*math.cos(p)/(d**1.5)
rows=[]
for r in base:
 x=groups[(r['region_original'],r['comuna_original'],r['tecnologia_original'])]
 assert x['n']==x['length_n']==int(r['registros_red']) and x['length_sum']>=0
 g=geoms[r['codigo_comuna']];_,ymin,_,ymax=g.bounds
 ref=g.representative_point().y
 lo=min(factors(ymin)+factors(ymax));hi=max(factors(ymin)+factors(ymax))
 # Chilean latitudes are negative; scales increase towards the equator.
 assert ymin<=ref<=ymax<0
 factor=sum(factors(ref))/2
 projected=x['length_sum']/1000
 rows.append({'codigo_comuna':r['codigo_comuna'],'comuna':r['comuna'],'region':r['region'],'registros_gpon':x['n'],'longitud_proyectada_3857_km':round(projected,6),'longitud_terrestre_estimada_km':round(projected*factor,6),'escenario_inferior_km':round(projected*lo,6),'escenario_superior_km':round(projected*hi,6),'latitud_referencia':round(ref,6),'factor_correccion':round(factor,8),'estado':'estimacion_por_latitud_no_medicion'})
assert sum(r['registros_gpon'] for r in rows)==311419
assert all(r['escenario_inferior_km']<=r['longitud_terrestre_estimada_km']<=r['escenario_superior_km'] for r in rows)
p=D/'infraco_longitud_gpon_comunal.csv';write(p,rows)
meta={'source':'https://licancabur.subtel.gob.cl/server/rest/services/Of468_Infraco_RedAcceso/MapServer/0','raw_group_sha256':sha(D/'infraco_length_groups.json'),'boundary_sha256':sha(geo),'csv_sha256':sha(p),'rows':99,'projected_total_km':sum(r['longitud_proyectada_3857_km'] for r in rows),'estimated_total_km':sum(r['longitud_terrestre_estimada_km'] for r in rows),'conditional_lower_km':sum(r['escenario_inferior_km'] for r in rows),'conditional_upper_km':sum(r['escenario_superior_km'] for r in rows),'audit':audit,'method':'WGS84 meridional/zonal ground scale relative to EPSG:3857; average at representative interior point. Scenarios use extreme commune latitudes and directions, conditional on all segments within attributed commune; not confidence intervals. Segment lengths sum, not unique routes, active fiber, customers or commercial availability.','period':'No acreditado'}
(D/'infraco_longitud_gpon_comunal.metadata.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print(json.dumps({k:meta[k] for k in ('projected_total_km','estimated_total_km','conditional_lower_km','conditional_upper_km')}),flush=True)
print('TOP',[(r['comuna'],r['longitud_terrestre_estimada_km']) for r in sorted(rows,key=lambda r:-r['longitud_terrestre_estimada_km'])[:5]],flush=True)
