"""Local exact overlays from already recovered communal clips. Never export geometry or census units."""
import argparse,csv,hashlib,json,math,time
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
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
        g=poly(shapely.transform(shape(f["geometry"]),T,interleaved=False))
        if g.area<=0:raise ValueError("nonpositive census geometry")
        z=f["properties"];gg.append(g);p.append(max(0,z["n_per"] or 0));v.append(max(0,z["n_vp"] or 0))
    cc=control[c]
    assert len(gg)==int(cc["unidades_tabuladas"]) and sum(p)==int(cc["poblacion_tabulada"]) and sum(v)==int(cc["viviendas_tabuladas"])
    return np.array(gg,dtype=object),np.array(p),np.array(v)
def weights(g,units,spatial_index=False):
    if g.is_empty:return np.zeros(len(units))
    shapely.prepare(g);full=shapely.covers(g,units);partial=shapely.intersects(g,units)&~full
    f=full.astype(float)
    if partial.any():
        u=units[partial]
        parts=shapely.get_parts(g)
        if spatial_index and len(parts)>16:
            # Only intersect geometries whose envelopes and interiors touch.
            a,b=shapely.STRtree(parts).query(u,predicate="intersects")
            sums=np.zeros(len(u))
            if len(a):np.add.at(sums,a,shapely.area(shapely.intersection(u[a],parts[b])))
            f[partial]=sums/shapely.area(u)
        else:f[partial]=shapely.area(shapely.intersection(u,g))/shapely.area(u)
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
    p=argparse.ArgumentParser();p.add_argument("--cache",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--cuts",nargs="+");p.add_argument("--all",action="store_true");p.add_argument("--seconds",type=float,default=120);p.add_argument("--workers",type=int,default=2);p.add_argument("--spatial-index",action="store_true");p.add_argument("--backfill",action="store_true",help="Recompute legacy communes and replace only after reconciliation");a=p.parse_args()
    if not 1<=a.workers<=4:raise ValueError("workers must be 1..4")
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
    legacy={r["cut"] for r in results if r["technology"]=="4g_5g" and ("operator_area" not in r or "population_estimate" not in r or "housing_estimate" not in r)}
    selected=sorted(commons,key=lambda c:int(control[c]["unidades_tabuladas"])) if a.all else a.cuts
    pending=([c for c in selected if c in legacy] if a.backfill else [])+[c for c in selected if c not in counts]
    def reconcile(old,new):
        # Compare existing quantitative fields before adding newly computed fields.
        def compare(x,y):
            if isinstance(x,dict):
                for k,v in x.items():
                    if k not in y:raise ValueError("missing legacy key "+k)
                    compare(v,y[k])
            elif isinstance(x,(int,float)) and not isinstance(x,bool):
                if not isinstance(y,(int,float)) or abs(x-y)>1e-4:raise ValueError("legacy numeric mismatch")
            elif x is None and y is not None:raise ValueError("legacy null changed")
        old_by={r["technology"]:r for r in old}
        for r in new:
            before=old_by[r["technology"]]
            for k in ("area","population_estimate","housing_estimate","population_denominator","housing_denominator","area_km2"):
                if k in before:compare(before[k],r[k])

    def compute(c):
        began=time.monotonic()
        batch=[]
        b=poly(shapely.transform(shape(commons[c]),T,interleaved=False));units,pop,viv=census(c,root,control)
        union={};netsets={}
        for t in ("4g","5g"):
            nets=[poly(shapely.from_wkb((metadata[t,o][1]/(c+".wkb")).read_bytes())) for o in OPS]
            netsets[t]=nets
            masks=split(b,nets);u=shapely.union_all(nets);union[t]=u
            area={m:100*g.area/b.area for m,g in masks.items()}
            assert abs(sum(area.values())-100)<1e-4
            f={m:weights(g,units,a.spatial_index) for m,g in masks.items() if m}
            z=sum(f.values(),np.zeros(len(units)))
            if not np.all(z<=1+1e-7):raise ValueError("census partition overlap")
            f[0]=np.clip(1-z,0,1) # includes any part of a census unit outside boundary
            def weighted(w):
                return describe({m:100*float(np.dot(w,x))/w.sum() for m,x in f.items()}) if w.sum()>0 else None
            ar=describe(area);pr=weighted(pop);vr=weighted(viv)
            for i,o in enumerate(OPS):assert abs(ar["individual_"+o.lower()]-100*nets[i].area/b.area)<1e-4
            assert abs(ar["union"]-100*u.area/b.area)<1e-4
            for w,res in [(pop,pr),(viv,vr)]:
                if res is not None:assert abs(res["union"]-100*float(np.dot(w,weights(u,units,a.spatial_index)))/w.sum())<1e-4
            batch.append({"cut":c,"technology":t,"period":"2025-06","area_km2":b.area/1e6,"population_denominator":int(pop.sum()),"housing_denominator":int(viv.sum()),"area":ar,"population_estimate":pr,"housing_estimate":vr,"publication":"review_required","method":"original 5G; 4G original Claro and quantized PBF remaining; EPSG:6933; areal census allocation"})
            print("VALIDATED",c,t,flush=True)
        a4,a5=union["4g"],union["5g"]
        cross={"both":a4.intersection(a5),"only_4g":a4.difference(a5),"only_5g":a5.difference(a4),"neither":b.difference(a4.union(a5))}
        areas={k:100*g.area/b.area for k,g in cross.items()}
        # Compare the same operator over technology, not a temporal transition.
        op_cross={}
        for i,op in enumerate(OPS):
            x,y=netsets["4g"][i],netsets["5g"][i];both=x.intersection(y).area
            vals={"both":both,"only_4g":x.area-both,"only_5g":y.area-both,"neither":b.area-x.area-y.area+both}
            assert min(vals.values())>=-b.area*1e-8
            op_cross[op.lower()]={k:100*max(0,v)/b.area for k,v in vals.items()}
        cross_f={k:weights(poly(g),units,a.spatial_index) for k,g in cross.items() if k!="neither"}
        total=sum(cross_f.values(),np.zeros(len(units)))
        assert np.all(total<=1+1e-7)
        cross_f["neither"]=np.clip(1-total,0,1)
        def cross_weight(w):
            return {k:100*float(np.dot(w,v))/w.sum() for k,v in cross_f.items()} if w.sum()>0 else None
        assert abs(sum(areas.values())-100)<1e-4
        for t,row in zip(("4g","5g"),batch):
            assert abs(areas["both"]+areas["only_"+t]-row["area"]["union"])<1e-4
            for name,w in (("population_estimate",pop),("housing_estimate",viv)):
                v=cross_weight(w)
                if v is not None:assert abs(v["both"]+v["only_"+t]-row[name]["union"])<1e-4
        batch.append({"cut":c,"technology":"4g_5g","period":"2025-06","area":areas,"operator_area":op_cross,"population_estimate":cross_weight(pop),"housing_estimate":cross_weight(viv),"population_denominator":int(pop.sum()),"housing_denominator":int(viv.sum()),"publication":"review_required","method":"actual set intersections of two collective layer unions"})
        return batch,round(time.monotonic()-began,2)
    timing=prev.get("timing_seconds",{}) if dest.exists() else {}
    errors=prev.get("errors",{}) if dest.exists() else {}
    def save(c,batch,elapsed):
        if c in counts:
            old=[r for r in results if r["cut"]==c]
            reconcile(old,batch)
            results[:]=[r for r in results if r["cut"]!=c]
            legacy.discard(c)
            print("BACKFILLED",c,flush=True)
        results.extend(batch);counts[c]=3
        timing[c]=elapsed
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps({**provenance,"rows":results,"timing_seconds":timing,"errors":errors,"communes_completed":len(counts),"communes_target":len(commons),"legacy_remaining":len(legacy),"scope":"national complete" if len(counts)==len(commons) else "partial nonrepresentative; no geometry published"},indent=2),encoding="utf8")
        tmp.replace(dest)
    # At most a small number of in-flight communes; finish them before exit.
    it=iter(pending)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        running={}
        def submit():
            if time.monotonic()-started>=a.seconds:return
            c=next(it,None)
            if c:running[pool.submit(compute,c)]=c
        for _ in range(a.workers):submit()
        while running:
            finished,_=wait(running,return_when=FIRST_COMPLETED)
            for job in finished:
                c=running.pop(job)
                try:
                    batch,elapsed=job.result();errors.pop(c,None);save(c,batch,elapsed)
                    print("CHECKPOINT",len(counts),c,elapsed,flush=True)
                except Exception as ex:
                    errors[c]=type(ex).__name__+": "+str(ex)[:300]
                    print("FAILED",c,errors[c],flush=True)
                submit()
    (out/"overlap-run-summary.json").write_text(json.dumps({"completed":len(counts),"target":len(commons),"legacy_remaining":len(legacy),"errors":errors,"workers":a.workers,"elapsed_seconds":round(time.monotonic()-started,2)},indent=2),encoding="utf8")
    print("DONE",len(results),"communes",len(counts),"of",len(commons),"elapsed_s",round(time.monotonic()-started,1),flush=True)
if __name__=="__main__":main()
