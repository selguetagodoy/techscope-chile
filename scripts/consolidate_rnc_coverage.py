"""Consolidate exactly eight validated research artifacts, without raw polygons."""
import csv, json, hashlib, math, sys
from pathlib import Path
from collections import Counter
source=Path(sys.argv[1]); dest=Path(sys.argv[2])
expected={(op,t) for op in ("Claro","Entel","Movistar","Wom") for t in ("4G","5G")}
with (dest/"universo_comunal.csv").open(encoding="utf-8-sig",newline="") as f:
    universe={r["codigo_comuna"]:r for r in csv.DictReader(f)}
assert len(universe)==346
rows=[]; metas=[]; seen=set()
for p in sorted(source.rglob("*.csv")):
    meta=json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
    assert hashlib.sha256(p.read_bytes()).hexdigest()==meta["result_sha256"]
    with p.open(encoding="utf-8",newline="") as f: layer=list(csv.DictReader(f))
    pair={(r["operador"],r["tecnologia"]) for r in layer}
    assert len(pair)==1 and pair<=expected and not pair&seen
    seen|=pair
    assert len(layer)==346 and {r["codigo_comuna"] for r in layer}==set(universe)
    assert meta["offset_requested_degrees"]==0.001 and meta["nominal_period"]=="2025-06"
    assert meta["boundary_revision"]=="70649a86311823beb6b5186042768a3569d852cc"
    assert "before spatial intersection" in meta["projection"]
    for r in layer:
        assert r["periodo_nominal"]=="2025-06"
        if r["codigo_comuna"]=="12202":
            assert all(not r[k] for k in ("superficie_comunal_km2","superficie_cubierta_km2","cobertura_territorial_pct"))
        else:
            total,covered,pct=[float(r[k]) for k in ("superficie_comunal_km2","superficie_cubierta_km2","cobertura_territorial_pct")]
            assert all(math.isfinite(x) for x in (total,covered,pct))
            assert total>0 and 0<=covered<=total+1e-6 and 0<=pct<=100
            assert abs(pct-100*covered/total)<0.01
            assert r["estado"]=="preliminar_simplificado"
    rows.extend(layer); metas.append({"operator":next(iter(pair))[0],"technology":next(iter(pair))[1],**meta})
assert seen==expected and len(rows)==2768 and len({(r["codigo_comuna"],r["operador"],r["tecnologia"]) for r in rows})==2768
assert len({m["boundary_sha256"] for m in metas})==1
rows.sort(key=lambda r:(r["codigo_comuna"],r["operador"],r["tecnologia"]))
out=dest/"cobertura_territorial_2025_06.csv"
with out.open("w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
summary=[]
for t in ("4G","5G"):
    counter=Counter(r["codigo_comuna"] for r in rows if r["tecnologia"]==t and r["cobertura_territorial_pct"] and float(r["cobertura_territorial_pct"])>0)
    summary.append({"technology":t,"positive_any":len(counter),"positive_all_four":sum(n==4 for n in counter.values()),"positive_one":sum(n==1 for n in counter.values()),"no_positive_intersection":345-len(counter)})
manifest={"source_workflow_run":47320057747,"nominal_period":"2025-06","status":"preliminary_simplified","rows":2768,"valid_rows":2760,"missing_rows":8,"boundary_revision":metas[0]["boundary_revision"],"boundary_sha256":metas[0]["boundary_sha256"],"simplification_requested_degrees":0.001,"csv_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"summary":summary,"layers":metas,"limitations":"Source-layer scope, completeness and current validity not established; positive intersections are not commercial service or population coverage. Zero is no intersection with a particular simplified source polygon. No sum of operator areas; no spatial union of layers is computed. Specific reuse license not established."}
(dest/"cobertura_territorial_2025_06.metadata.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"rows":len(rows),"summary":summary,"sha256":manifest["csv_sha256"]},ensure_ascii=False))
