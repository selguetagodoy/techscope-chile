"""Independent arithmetic and grain validation of research snapshot. No source rows exported."""
from audit_territorial_atlas import *
import math
def num(x):
    if x is None or not str(x).strip(): return None
    v=float(x)
    if not math.isfinite(v): raise ValueError(x)
    return v
def norm(x): return str(x).strip().zfill(5)
def check():
    out={}
    def load(name): return parse(blob(ROOT,RNC,PREFIX+name))[1]
    def report(name,rows,keys,pcts):
        unique={tuple(r.get(k) for k in keys) for r in rows}
        out[name]={"rows":len(rows),"duplicate_keys":len(rows)-len(unique),"nulls":{},"out_of_range":{}}
        for p in pcts:
            vals=[num(r.get(p)) for r in rows]
            out[name]["nulls"][p]=vals.count(None)
            out[name]["out_of_range"][p]=sum(v is not None and not 0<=v<=100 for v in vals)
        return rows
    matrix=report("matrix",load(REQUIRED[0]),["codigo_comuna","operador","tecnologia","periodo_nominal"],["superficie_cubierta_pct"])
    cov={(norm(r["codigo_comuna"]),r["operador"].lower(),r["tecnologia"].lower()):num(r["superficie_cubierta_pct"]) for r in matrix}
    out["matrix"]["operators"]=sorted({r["operador"] for r in matrix})
    out["matrix"]["periods"]=sorted({r["periodo_nominal"] for r in matrix})
    out["matrix"]["null_only_antartica"]=all(norm(r["codigo_comuna"])=="12202" for r in matrix if num(r["superficie_cubierta_pct"]) is None)
    out["matrix"]["method_counts"]={m:sum(r["metodo"]==m for r in matrix) for m in sorted({r["metodo"] for r in matrix})}
    pop={}
    unions={}
    for tech,idx,uidx in [("4g",3,7),("5g",4,9)]:
        metrics=["poblacion_estimacion_area_pct","viviendas_particulares_estimacion_area_pct"]
        rows=report("population_"+tech,load(REQUIRED[idx]),["codigo_comuna","operador","tecnologia","periodo_nominal"],metrics)
        pop[tech]={(norm(r["codigo_comuna"]),r["operador"].lower()):r for r in rows}
        u=report("union_population_"+tech,load(REQUIRED[uidx]),["codigo_comuna","tecnologia","periodo_nominal"],metrics)
        unions[tech]={norm(r["codigo_comuna"]):r for r in u}
        den=["poblacion_tabulada","viviendas_particulares_tabuladas","poblacion_oficial_ine","unidades_tabuladas"]
        checks={"comparable_groups":0,"denominator_mismatch":0,"union_below_max_population":0,"union_below_max_housing":0,"missing_groups":0}
        for cut,ur in unions[tech].items():
            group=[r for (c,o),r in pop[tech].items() if c==cut]
            if len(group)!=4:
                checks["missing_groups"]+=1;continue
            if any(num(r[k])!=num(ur[k]) for k in den for r in group):
                checks["denominator_mismatch"]+=1;continue
            checks["comparable_groups"]+=1
            for m,flag in zip(metrics,["union_below_max_population","union_below_max_housing"]):
                vals=[num(r[m]) for r in group]
                uv=num(ur[m])
                if uv is not None and None not in vals and uv+0.0001<max(vals):checks[flag]+=1
        out["union_population_"+tech]["checks"]=checks
    union5=report("union_area_5g",load(REQUIRED[8]),["codigo_comuna","tecnologia","periodo_nominal"],["union_4_operadores_pct","interseccion_4_operadores_pct","sin_interseccion_con_capas_pct"])
    for tech,rows,uk,ik in [("4g",list(unions["4g"].values()),"union_territorial_pct","interseccion_territorial_pct"),("5g",union5,"union_4_operadores_pct","interseccion_4_operadores_pct")]:
        result={"comparable_groups":0,"union_below_max":0,"intersection_above_min":0,"union_above_sum":0,"union_complement_error":0}
        for r in rows:
            cut=norm(r["codigo_comuna"])
            vals=[cov.get((cut,o,tech)) for o in ("claro","entel","movistar","wom")]
            u,i=num(r.get(uk)),num(r.get(ik))
            if None in vals or u is None or i is None:continue
            result["comparable_groups"]+=1
            result["union_below_max"]+=u+0.0001<max(vals)
            result["intersection_above_min"]+=i>min(vals)+0.0001
            result["union_above_sum"]+=u>sum(vals)+0.0001
            if tech=="5g":result["union_complement_error"]+=abs(u+num(r["sin_interseccion_con_capas_pct"])-100)>0.0001
        out["union_area_"+tech+"_checks"]=result
    st=load(REQUIRED[10]);out["station_grains"]={f"{a}|{b}":sum(int(r["registros"]) for r in st if r["inventario"]==a and r["periodo"]==b) for a,b in sorted({(r["inventario"],r["periodo"]) for r in st})}
    out["station_duplicates"]=len(st)-len({tuple(r[k] for k in ("periodo","inventario","codigo_comuna","empresa_original","tecnologia")) for r in st})
    master=parse(blob(CDI,UP,"data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv"))[1]
    out["territory"]={"communes":len({norm(r["comuna"]) for r in master}),"provinces":len({str(r["provincia"]).zfill(3) for r in master}),"regions":len({str(r["region"]).zfill(2) for r in master})}
    geom=json.loads(blob(CDI,UP,"geo/chile_communes.geojson"))
    out["territory"]["geometry"]=len(geom["features"])
    out["territory"]["geometry_missing"]=sorted({norm(r["comuna"]) for r in master}-{norm(f["properties"]["commune_code"]) for f in geom["features"]})
    dest=ROOT/"qa"/"territorial-atlas-statistics.json"
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps(out,ensure_ascii=True,indent=2))
if __name__=="__main__":check()
