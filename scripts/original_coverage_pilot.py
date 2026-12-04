"""Exact (not server-generalized) coverage pilot using the local original public responses."""
from pathlib import Path
import csv, json, hashlib, math, time, gc
import numpy as np
import shapely
from shapely.geometry import shape,box
from shapely import STRtree,union_all
from pyproj import Transformer
from census_sensitivity import calculate,get_census
D=Path(__file__).parent
T=Transformer.from_crs(4326,6933,always_xy=True).transform
CODES=['15101','01101','02101','03101','04101','05101','13101','06101','07101','16101','08101','09101','14101','10101','11101','12101','01403','01405','05201','02203','15201','08314','13203','11303']
FILES=[('Claro','5G'),('Entel','5G'),('Movistar','5G'),('Wom','5G'),('Claro','4G')]
def flatten(g):
    if g.is_empty:return
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from flatten(p)
def layer(path):
    raw=path.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    j=json.loads(raw);assert j['type']=='FeatureCollection' and len(j['features'])==1
    g=shape(j['features'][0]['geometry']);arr=shapely.get_parts(g)
    arr=shapely.transform(arr,T,interleaved=False)
    bad=~shapely.is_valid(arr)
    if bad.any():
        repaired=shapely.make_valid(arr[bad])
        arr=np.concatenate((arr[~bad],np.array([p for x in repaired for p in flatten(x)],dtype=object)))
    arr=arr[~shapely.is_empty(arr)]
    assert len(arr) and shapely.is_valid(arr).all()
    return arr,STRtree(arr),sha
def territory(g,poly,tree):
    ids=tree.query(g,predicate='intersects')
    if not len(ids):return 0.
    covered=union_all(shapely.intersection(poly[ids],g))
    pct=covered.area/g.area*100
    assert -1e-7<=pct<=100+1e-6
    return min(100,max(0,pct))
def dump(path,obj):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8');temp.replace(path)
def main():
    with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:control={x['codigo_comuna']:x for x in csv.DictReader(f)}
    out=D/'census_original_coverage';out.mkdir(exist_ok=True)
    cache={}
    for c in CODES:
        g,p,v=get_census(c)
        assert len(g)==int(control[c]['unidades_tabuladas']) and p.sum()==int(control[c]['poblacion_tabulada']) and v.sum()==int(control[c]['viviendas_tabuladas'])
        cache[c]=(g,p,v)
    print('CENSUS_VALIDATED',len(cache),sum(len(x[0]) for x in cache.values()),flush=True)
    commune_geo=json.loads((D/'chile_communes.geojson').read_bytes())
    communes={}
    for f in commune_geo['features']:
        c=str(f['properties']['commune_code']).zfill(5)
        g=shapely.transform(shape(f['geometry']),T,interleaved=False)
        if not g.is_valid:g=shapely.make_valid(g)
        g=union_all(list(flatten(g)))
        assert g.area>0 and c not in communes
        communes[c]=g
    assert len(communes)==345 and set(control)-set(communes)=={'12202'}
    for op,t in FILES:
        target=out/f'{op}_{t}_population.json'
        territorial=out/f'{op}_{t}_territory.json'
        if target.exists() and territorial.exists():continue
        path=D/f'{op}_{t}_jun25_RNC.geojson'
        start=time.monotonic();poly,tree,sha=layer(path);print('LAYER',op,t,len(poly),'seconds',round(time.monotonic()-start,1),flush=True)
        rows=[]
        for c,(g,p,v) in cache.items():
            r={'codigo_comuna':c,'operador':op,'tecnologia':t,'periodo_nominal':'2025-06','geometria':'original_sin_simplificacion_solicitada','source_sha256':sha,'unidades_tabuladas':len(g),'poblacion_tabulada':int(p.sum()),'viviendas_particulares_tabuladas':int(v.sum()),'poblacion_oficial_ine':int(control[c]['poblacion_oficial_ine']),**calculate(g,p,v,poly,tree)}
            assert r['lower_pop_pct']<=r['area_pop_pct']+1e-6<=r['upper_pop_pct']+1e-6
            rows.append(r);print('POP',c,op,t,r['area_pop_pct'],flush=True)
        dump(target,{'source':f'https://licancabur.subtel.gob.cl/server/rest/services/{op}_{t}_jun25_RNC/MapServer/0','sha256':sha,'rows':rows})
        # Compute all communal areas from the same original source. No inferred missing coverage.
        tr=[]
        for c,g in communes.items():
            p=territory(g,poly,tree)
            tr.append({'codigo_comuna':c,'operador':op,'tecnologia':t,'periodo_nominal':'2025-06','superficie_comunal_km2':round(g.area/1e6,6),'cobertura_territorial_pct':round(p,6),'source_sha256':sha,'estado':'preliminar_original'})
            if len(tr)%50==0:print('AREA',op,t,len(tr),flush=True)
        assert len(tr)==345
        tr.append({'codigo_comuna':'12202','operador':op,'tecnologia':t,'periodo_nominal':'2025-06','superficie_comunal_km2':None,'cobertura_territorial_pct':None,'source_sha256':sha,'estado':'sin_geometria_comunal'})
        dump(territorial,{'source':f'https://licancabur.subtel.gob.cl/server/rest/services/{op}_{t}_jun25_RNC/MapServer/0','sha256':sha,'rows':tr})
        print('COMPLETE',op,t,'seconds',round(time.monotonic()-start,1),flush=True)
        del poly,tree;gc.collect()
if __name__=='__main__':main()
