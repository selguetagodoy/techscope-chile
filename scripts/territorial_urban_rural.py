"""Local-only INE urban/rural classification join. Exact source key, no inference."""
import argparse,csv,json,hashlib,time
from pathlib import Path
import requests
from collections import Counter
import numpy as np,shapely
from territorial_overlap_pilot import census,weights,digest,poly,OPS
URL="https://services5.arcgis.com/hUyD8u3TeZLKPe4T/ArcGIS/rest/services/Censo2024_v2/FeatureServer/5/query"
def get(session,params):
    r=session.get(URL,params={**params,"f":"json"},timeout=(10,45));r.raise_for_status();j=r.json()
    if "error" in j:raise ValueError(j["error"])
    return j
def classify(root,c,s):
    raw=(root/"census_cache"/(c+".geojson")).read_bytes()
    fs=json.loads(raw)["features"]
    ids={f["properties"]["OBJECTID"]:f["properties"] for f in fs};assert len(ids)==len(fs)
    remote=get(s,{"where":f"CUT={int(c)} AND MZ_BASE_CENSO=1","returnIdsOnly":"true"})["objectIds"]
    assert set(remote)==set(ids),"source key universe changed"
    match={}
    for start in range(0,len(remote),500):
        batch=sorted(remote)[start:start+500]
        j=get(s,{"objectIds":",".join(map(str,batch)),"outFields":"OBJECTID,CUT,MANZENT,AREA_C,n_per,n_vp","returnGeometry":"false"})
        attrs=[f["attributes"] for f in j["features"]];assert len(attrs)==len(batch)
        for a in attrs:
            oid=a["OBJECTID"];old=ids[oid]
            assert oid not in match and int(a["CUT"])==int(c)
            assert all(a[k]==old[k] for k in ("MANZENT","n_per","n_vp"))
            area=str(a["AREA_C"]).strip()
            if area not in ("URBANO","RURAL"):raise ValueError("unknown AREA_C coding: "+area)
            match[oid]=area
    assert set(match)==set(ids)
    return np.array([match[f["properties"]["OBJECTID"]] for f in fs]),hashlib.sha256(raw).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument("--cache",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--cuts",nargs="+",required=True);a=p.parse_args()
    root=a.cache.resolve();out=a.out.resolve()
    if out.is_relative_to(Path(__file__).resolve().parents[1]):raise ValueError("local output only")
    out.mkdir(parents=True,exist_ok=True)
    control={r["codigo_comuna"]:r for r in csv.DictReader((root/"censo2024_reconciliacion_comunal.csv").open(encoding="utf8"))}
    boundary=digest(root/"chile_communes.geojson")
    folders={}
    for t in ("4g","5g"):
        for op in OPS:
            raw=root/(f"{op}_{t.upper()}_jun25_RNC.geojson" if t=="5g" or op=="Claro" else f"{op}_4G_native_response.pbf")
            h=digest(raw);folders[t,op]=root/("union_"+t+"_cache")/(op+"_"+h[:12]+"_"+boundary[:12])
    rows=[];s=requests.Session()
    for c in a.cuts:
        labels,ch=classify(root,c,s);units,pop,viv=census(c,root,control)
        for t in ("4g","5g"):
            nets=[shapely.from_wkb((folders[t,o]/(c+".wkb")).read_bytes()) for o in OPS]
            u=shapely.union_all(nets);f=weights(poly(u),units,True)
            for label,name in (("URBANO","urban"),("RURAL","rural")):
                mask=labels==label
                for kind,w in (("population",pop),("housing",viv)):
                    den=int(w[mask].sum());num=float(np.dot(w[mask],f[mask]))
                    rows.append({"cut":c,"technology":t,"stratum":name,"universe":kind,"numerator":num,"denominator":den,"value":100*num/den if den else None,"source_cache_sha256":ch,"publication":"review_required"})
            for kind,w in (("population",pop),("housing",viv)):
                subset=[r for r in rows if r["cut"]==c and r["technology"]==t and r["universe"]==kind]
                assert sum(r["denominator"] for r in subset)==w.sum()
                assert abs(sum(r["numerator"] for r in subset)-np.dot(w,f))<1e-5
        print("VALIDATED AREA_C",c,Counter(labels),flush=True)
        tmp=out/"urban-rural.tmp";tmp.write_text(json.dumps({"rows":rows,"source":URL,"classification":"AREA_C URBANO/RURAL; exact OBJECTID MANZENT and totals; census strata not land-use polygons","publication":"review_required","scope":"nonrepresentative pilot"},indent=2),encoding="utf8");tmp.replace(out/"urban-rural.json")
if __name__=="__main__":main()
