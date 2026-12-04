"""Compute preliminary communal coverage from public SUBTEL polygons.
No address-level queries, no raw geometry publication. Inputs: 2025-06 named
layers and versioned 345-feature commune cartography. Missing Antartica = null.
"""
import argparse, csv, hashlib, json, math, time
from pathlib import Path
import requests
from shapely.geometry import shape
from shapely import make_valid, union_all, STRtree
from shapely.ops import transform
from pyproj import Transformer

BASE="https://licancabur.subtel.gob.cl/server/rest/services"
OPERATORS=("Claro","Entel","Movistar","Wom")
PROJECTION=Transformer.from_crs("EPSG:4326","EPSG:6933",always_xy=True).transform

def polygon_parts(g):
    if g.is_empty: return
    if g.geom_type=="Polygon":
        yield g
    elif hasattr(g,"geoms"):
        for part in g.geoms:
            yield from polygon_parts(part)

def polygonal(g):
    parts=list(polygon_parts(g if g.is_valid else make_valid(g)))
    return union_all(parts) if parts else None

def area(g):
    return g.area/1e6

def fetch(op,tech,offset):
    url=f"{BASE}/{op}_{tech}_jun25_RNC/MapServer/0"
    params={"where":"1=1","outFields":"*","returnGeometry":"true","outSR":4326,"f":"geojson"}
    if offset is not None: params["maxAllowableOffset"]=offset
    with requests.Session() as s:
        s.headers["User-Agent"]="TechScope-Chile-public-research/1.0"
        m=s.get(url,params={"f":"json"},timeout=(10,40))
        m.raise_for_status()
        meta=m.json()
        assert meta.get("geometryType")=="esriGeometryPolygon" and "Query" in meta.get("capabilities","")
        c=s.get(url+"/query",params={"where":"1=1","returnCountOnly":"true","f":"json"},timeout=(10,40))
        c.raise_for_status()
        assert c.json().get("count")==1
        response=s.get(url+"/query",params=params,timeout=(15,180))
        response.raise_for_status()
        raw=response.content
        payload=json.loads(raw)
        assert payload.get("type")=="FeatureCollection" and len(payload["features"])==1
        assert payload["features"][0]["geometry"]["type"] in ("Polygon","MultiPolygon")
        return payload,{"source_url":response.url,"nominal_period":"2025-06","retrieved_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"sha256_source_response":hashlib.sha256(raw).hexdigest(),"source_bytes":len(raw),"offset_requested_degrees":offset,"source_count":1,"license":"Not established"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--operator",choices=OPERATORS,required=True)
    p.add_argument("--technology",choices=("4G","5G"),required=True)
    p.add_argument("--offset",type=float,default=0.001)
    p.add_argument("--full",action="store_true")
    p.add_argument("--geometry",type=Path,required=True)
    p.add_argument("--universe",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--boundary-revision",required=True)
    a=p.parse_args()
    if not a.full and not 0<a.offset<=0.001: raise ValueError("Unsupported simplification")
    with a.universe.open(encoding="utf-8-sig",newline="") as f:
        u={r["codigo_comuna"]:r for r in csv.DictReader(f)}
    assert len(u)==346
    geo=json.loads(a.geometry.read_bytes())
    communes={}
    for feature in geo["features"]:
        code=str(feature["properties"]["commune_code"]).zfill(5)
        if code in communes: raise ValueError("Duplicate boundary")
        g=polygonal(transform(PROJECTION,shape(feature["geometry"])))
        assert g is not None and not g.is_empty
        communes[code]=g
    assert set(u)-set(communes)=={"12202"} and not set(communes)-set(u)
    payload,meta=fetch(a.operator,a.technology,None if a.full else a.offset)
    original=shape(payload["features"][0]["geometry"])
    parts=[]
    for p in polygon_parts(original):
        projected=transform(PROJECTION,p)
        parts.extend(polygon_parts(projected if projected.is_valid else make_valid(projected)))
    assert parts
    tree=STRtree(parts)
    result=[]
    for code,record in sorted(u.items()):
        row={"codigo_comuna":code,"comuna":record["comuna"],"region":record["region"],"operador":a.operator,"tecnologia":a.technology,"periodo_nominal":"2025-06","superficie_comunal_km2":None,"superficie_cubierta_km2":None,"cobertura_territorial_pct":None,"estado":"sin_geometria_comunal"}
        if code in communes:
            g=communes[code]
            total=area(g)
            assert math.isfinite(total) and total>0
            pieces=[]
            for i in tree.query(g,predicate="intersects"):
                pieces.extend(polygon_parts(parts[int(i)].intersection(g)))
            covered=area(union_all(pieces)) if pieces else 0.0
            assert math.isfinite(covered) and 0<=covered<=total*(1+1e-9),(code,covered,total)
            covered=min(total,covered)
            row.update(superficie_comunal_km2=round(total,6),superficie_cubierta_km2=round(covered,6),cobertura_territorial_pct=round(100*covered/total,6),estado="preliminar_simplificado" if not a.full else "preliminar_completo")
        result.append(row)
    assert len(result)==346 and sum(r["cobertura_territorial_pct"] is not None for r in result)==345
    a.output.mkdir(parents=True,exist_ok=True)
    stem=f"{a.operator}_{a.technology}"
    csvpath=a.output/(stem+".csv")
    with csvpath.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(result[0]),lineterminator="\n")
        w.writeheader();w.writerows(result)
    meta.update({"boundary_revision":a.boundary_revision,"boundary_sha256":hashlib.sha256(a.geometry.read_bytes()).hexdigest(),"projection":"EPSG:6933 equal area; all geometries projected before spatial intersection","result_rows":346,"valid_boundary_rows":345,"missing_boundary":["12202"],"polygon_parts":len(parts),"positive_communes":sum((r["superficie_cubierta_km2"] or 0)>0 for r in result),"result_sha256":hashlib.sha256(csvpath.read_bytes()).hexdigest(),"limitations":"Not commercial availability or measured performance; nominal date only. Simplification may bias small areas. Zero means no intersection with this specific source polygon, not absence of service."})
    (a.output/(stem+".json")).write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(meta,ensure_ascii=False))

if __name__=="__main__": main()
