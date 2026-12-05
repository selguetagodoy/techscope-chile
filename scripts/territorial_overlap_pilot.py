"""Local exact overlays from already recovered communal clips. Never export geometry or census units."""
import argparse,csv,hashlib,json,math,time
from pathlib import Path
import numpy as np,shapely
from shapely.geometry import shape
from shapely.ops import transform
from pyproj import Transformer
OPS=("Claro","Entel","Movistar","Wom")
T=Transformer.from_crs(4326,6933,always_xy=True).transform
def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(p.read_bytes())
def poly(g):
    if g.is_empty:return shapely.GeometryCollection()
    if not g.is_valid:g=shapely.make_valid(g)
    if g.geom_type in ("Polygon","MultiPolygon"):return g
    if hasattr(g,"geoms"):return shapely.union_all([poly(x) for x in g.geoms])
    return shapely.GeometryCollection()
def split(boundary,networks):
    masks={0:boundary}
    for i,net in enumerate(networks):
        result={}
        for m,g in masks.items():
            inside=poly(g.intersection(net));outside=poly(g.difference(net))
            if not outside.is_empty:result[m]=outside
            if not inside.is_empty:result[m|(1<<i)]=inside
        masks=result
    return masks
def census(c,root,control):
    features=read(root/"census_cache"/(c+".geojson"))["features"]
    gg=[];p=[];v=[]
    for f in features:
        g=poly(transform(T,shape(f["geometry"])))
        if g.area<=0:raise ValueError("nonpositive census geometry")
        z=f["properties"];gg.append(g);p.append(max(0,z["n_per"] or 0));v.append(max(0,z["n_vp"] or 0))
    cc=control[c]
    assert len(gg)==int(cc["unidades_tabuladas"]) and sum(p)==int(cc["poblacion_tabulada"]) and sum(v)==int(cc["viviendas_tabuladas"])
    return np.array(gg,dtype=object),np.array(p),np.array(v)
def weights(g,units):
    if g.is_empty:return np.zeros(len(units))
    shapely.prepare(g);full=shapely.covers(g,units);partial=shapely.intersects(g,units)&~full
    f=full.astype(float)
    if partial.any():f[partial]=shapely.area(shapely.intersection(units[partial],g))/shapely.area(units[partial])
    if not np.all((f>=-1e-8)&(f<=1+1e-8)):raise ValueError("fraction out of bounds")
    return np.clip(f,0,1)
def describe(vals):
    result={f"exactly_{i}":sum(v for m,v in vals.items() if m.bit_count()==i) for i in range(5)}
    result["union"]=sum(v for m,v in vals.items() if m)
    for i,o in enumerate(OPS):
        result["exclusive_"+o.lower()]=vals.get(1<<i,0)
        result["marginal_"+o.lower()]=vals.get(1<<i,0)
        result["individual_"+o.lower()]=sum(v for m,v in vals.items() if m&(1<<i))
        for j in range(i+1,4):result["pair_"+o.lower()+"_"+OPS[j].lower()]=sum(v for m,v in vals.items() if m&(1<<i) and m&(1<<j))
    assert abs(sum(result[f"exactly_{i}"] for i in range(5))-100)<1e-4
    assert abs(sum(result["individual_"+o.lower()] for o in OPS)-sum(i*result[f"exactly_{i}"] for i in range(5)))<1e-4
    return {k:round(float(v),6) for k,v in result.items()}
def main():
    p=argparse.ArgumentParser();p.add_argument("--cache",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--cuts",nargs="+");p.add_argument("--all",action="store_true");p.add_argument("--seconds",type=float,default=45);a=p.parse_args()
    if bool(a.cuts)==a.all:raise ValueError("choose --cuts or --all")
    started=time.monotonic()
    root=a.cache.resolve();out=a.out.resolve();repo=Path(__file__).resolve().parents[1]
    if out.is_relative_to(repo):raise ValueError("local-only output required")
    out.mkdir(parents=True,exist_ok=True)
    boundary=root/"chile_communes.geojson";bh=digest(boundary)
    commons={str(f["properties"]["commune_code"]).zfill(5):f["geometry"] for f in read(boundary)["features"]}
    with (root/"censo2024_reconciliacion_comunal.csv").open(encoding="utf8") as h:control={r["codigo_comuna"]:r for r in csv.DictReader(h)}
    metadata={}
    for t in ("4g","5g"):
        for op in OPS:
            raw=root/(f"{op}_{t.upper()}_jun25_RNC.geojson" if t=="5g" or op=="Claro" else f"{op}_4G_native_response.pbf")
            sha=digest(raw);folder=root/("union_"+t+"_cache")/(op+"_"+sha[:12]+"_"+bh[:12])
            assert folder.is_dir()
            metadata[t,op]=(sha,folder)
    provenance={"boundary_sha256":bh,"source_sha256":{t+"/"+o:v[0] for (t,o),v in metadata.items()}}
    dest=out/"overlap-pilot.json"
    results=[]
    if dest.exists():
        prev=read(dest)
        assert all(prev[k]==v for k,v in provenance.items()),"different source revision"
        results=prev["rows"]
    counts={}
    for row in results:counts[row["cut"]]=counts.get(row["cut"],0)+1
    assert all(v==3 for v in counts.values()),"incomplete checkpoint"
    pending=[c for c in (sorted(commons,key=lambda c:int(control[c]["unidades_tabuladas"])) if a.all else a.cuts) if c not in counts]
    for c in pending:
        if time.monotonic()-started>=a.seconds:break
        batch=[]
        b=poly(transform(T,shape(commons[c])));units,pop,viv=census(c,root,control)
        union={}
        for t in ("4g","5g"):
            nets=[poly(shapely.from_wkb((metadata[t,o][1]/(c+".wkb")).read_bytes())) for o in OPS]
            masks=split(b,nets);u=shapely.union_all(nets);union[t]=u
            area={m:100*g.area/b.area for m,g in masks.items()}
            assert abs(sum(area.values())-100)<1e-4
            f={m:weights(g,units) for m,g in masks.items() if m}
            z=sum(f.values(),np.zeros(len(units)))
            if not np.all(z<=1+1e-7):raise ValueError("census partition overlap")
            f[0]=np.clip(1-z,0,1) # includes any part of a census unit outside boundary
            def weighted(w):
                return describe({m:100*float(np.dot(w,x))/w.sum() for m,x in f.items()}) if w.sum()>0 else None
            ar=describe(area);pr=weighted(pop);vr=weighted(viv)
            for i,o in enumerate(OPS):assert abs(ar["individual_"+o.lower()]-100*nets[i].area/b.area)<1e-4
            assert abs(ar["union"]-100*u.area/b.area)<1e-4
            for w,res in [(pop,pr),(viv,vr)]:
                if res is not None:assert abs(res["union"]-100*float(np.dot(w,weights(u,units)))/w.sum())<1e-4
            batch.append({"cut":c,"technology":t,"period":"2025-06","area_km2":b.area/1e6,"population_denominator":int(pop.sum()),"housing_denominator":int(viv.sum()),"area":ar,"population_estimate":pr,"housing_estimate":vr,"publication":"review_required","method":"original 5G; 4G original Claro and quantized PBF remaining; EPSG:6933; areal census allocation"})
            print("VALIDATED",c,t,flush=True)
        a4,a5=union["4g"],union["5g"]
        cross={"both":a4.intersection(a5),"only_4g":a4.difference(a5),"only_5g":a5.difference(a4),"neither":b.difference(a4.union(a5))}
        areas={k:100*g.area/b.area for k,g in cross.items()}
        assert abs(sum(areas.values())-100)<1e-4
        batch.append({"cut":c,"technology":"4g_5g","period":"2025-06","area":areas,"publication":"review_required","method":"actual set intersections of two collective layer unions"})
        results.extend(batch);counts[c]=3
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps({**provenance,"rows":results,"communes_completed":len(counts),"communes_target":len(commons),"scope":"national complete" if len(counts)==len(commons) else "partial nonrepresentative; no geometry published"},indent=2),encoding="utf8")
        tmp.replace(dest)
    print("DONE",len(results),"communes",len(counts),"of",len(commons),"elapsed_s",round(time.monotonic()-started,1),flush=True)
if __name__=="__main__":main()
