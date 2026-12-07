"""Normalized atlas model. RNC facts are research-only until individual release approval."""
from pathlib import Path
from collections import defaultdict
import csv, hashlib, io, json, math, subprocess, os
ROOT=Path(__file__).resolve().parents[2]
RNC="67bd402d4616e6e32bbcde871aae2adaacf1ea4a"
CDI="d371c94288ad5e5f40424fefa5abf6685dac9196"
PREFIX="data/rnc/research-warehouse/"
def sha(b):return hashlib.sha256(b).hexdigest()
def records(b):return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))
def num(x):
    try:v=float(x);return v if math.isfinite(v) else None
    except (ValueError,TypeError):return None
def cut(x):
    v=str(x).strip().zfill(5)
    if len(v)!=5 or not v.isdecimal():raise ValueError(x)
    return v
def gitblob(repo,ref,p):return subprocess.check_output(["git","-C",str(repo),"show",ref+":"+p])
def model(source,private=False):
    catalog={};sources={};facts=defaultdict(list);seen=set()
    def sourcefile(path,rnc=False):
        b=gitblob(ROOT,RNC,PREFIX+path) if rnc else gitblob(source,CDI,path)
        key=("rnc/" if rnc else "cdi/")+path
        sources[key]={"version":RNC if rnc else CDI,"sha256":sha(b),"bytes":len(b),"publication":"review_required" if rnc else "existing_public_source_review_terms","url":f"https://github.com/selguetagodoy/{'techscope-chile' if rnc else 'Chile-Digital-Inclusion'}/blob/{RNC if rnc else CDI}/{PREFIX if rnc else ''}{path}"}
        return key,records(b)
    def metric(id,family,label,unit,universe,method,agg,scope="territorial"):
        catalog[id]={"family":family,"label":label,"unit":unit,"universe":universe,"method":method,"aggregation":agg,"scope":scope}
    def emit(id,c,p,v,src,operator=None,technology=None,numerator=None,denominator=None,method=None,validation="source_checked",network=None):
        if c not in territories:raise ValueError(("unknown CUT",c))
        key=(id,c,p,operator,technology,network)
        if key in seen:raise ValueError(("duplicate grain",key))
        seen.add(key)
        meta=catalog[id]
        if meta["unit"]=="%" and v is not None and not 0<=v<=100.000001:raise ValueError((id,c,v))
        facts[meta["family"]].append({"indicator":id,"cut":c,"period":p,"operator":operator,"technology":technology,"network":network,"value":v,"numerator":numerator,"denominator":denominator,"method":method or meta["method"],"source":src,"validation":validation,"publication":sources[src]["publication"]})
    sid,master=sourcefile("data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv")
    territories={cut(r["comuna"]):{"cut":cut(r["comuna"]),"name":r["comuna_nombre"],"region":str(r["region"]).zfill(2),"region_name":r["region_nombre"],"province":str(r["provincia"]).zfill(3),"province_name":r["provincia_nombre"],"geometry":cut(r["comuna"])!="12202","pndr":None,"population":None} for r in master}
    assert len(territories)==346 and len({r["province"] for r in territories.values()})==56
    for id,label,count in [("no_internet","Hogares sin internet","hogares_sin_internet"),("fixed_internet","Hogares con internet fijo","hogares_con_internet_fija"),("mobile_internet","Hogares con internet movil","hogares_con_internet_movil"),("computer","Hogares con computador","hogares_con_computador"),("mobile_dependence","Dependencia movil (definicion CDI)","hogares_trampa_movil"),("rural_households","Hogares rurales","hogares_rurales")]:
        metric(id,"inclusion",label,"%","hogares segun indicador censal","Censo 2024 / maestro CDI","ratio")
        for r in master:
            # The upstream dictionary must establish denominators for each metric; only the explicitly verified one is aggregated.
            den=num(r["hogares_validos_internet"]) if id=="no_internet" else None
            emit(id,cut(r["comuna"]),"2024",num(r.get(count+"_pct")),sid,numerator=num(r.get(count+"_n")),denominator=den)
    for field,label in [("pct_hacinamiento","Hacinamiento"),("pct_hacinamiento_critico","Hacinamiento critico"),("pct_no_propietario","No propietarios"),("pct_arrendatario","Arrendatarios"),("pct_tenencia_irregular","Tenencia irregular"),("pct_monoparental","Hogares monoparentales"),("pct_hogares_con_nna","Hogares con NNA"),("pct_hogares_con_mayores","Hogares con personas mayores"),("pct_hogares_con_discapacidad","Hogares con discapacidad"),("pct_jefatura_femenina","Jefatura femenina"),("pct_hogares_multigeneracionales","Hogares multigeneracionales")]:
        metric(field,"inclusion",label,"%","hogares segun variable del maestro","Censo 2024 / maestro CDI","none")
        for r in master:emit(field,cut(r["comuna"]),"2024",num(r.get(field)),sid)
    for m in ("2026m03","2026m06","2026m09"):
        if "fixed_residential" not in catalog:metric("fixed_residential","adoption","Conexiones fijas residenciales","conexiones","conexiones residenciales","SUBTEL","sum")
        if "fixed_per_households" not in catalog:metric("fixed_per_households","adoption","Conexiones residenciales por 100 hogares","tasa","conexiones / hogares Censo 2024","SUBTEL / Censo","ratio")
        for r in master:
            c=cut(r["comuna"]);n=num(r.get("subtel_fixed_connections_residential_"+m));den=num(r.get("hogares_total"))
            emit("fixed_residential",c,m,n,sid)
            emit("fixed_per_households",c,m,num(r.get("subtel_fixed_residential_per_100_censo_households_"+m)),sid,numerator=n,denominator=den)
    quality=[("download","Descarga","Mbps","download_mbps_test_weighted"),("upload","Subida","Mbps","upload_mbps_test_weighted"),("latency","Latencia","ms","latency_ms_test_weighted"),("loaded_down","Latencia bajo carga descarga","ms","loaded_latency_down_ms_test_weighted"),("loaded_up","Latencia bajo carga subida","ms","loaded_latency_up_ms_test_weighted"),("tests","Pruebas","pruebas","tests"),("devices","Suma de dispositivos por tesela","registros","devices_sum_across_tiles")]
    for id,label,unit,field in quality:metric(id,"performance",label,unit,"pruebas Ookla territoriales","ponderacion por pruebas; dispositivos no unicos","sum" if id in ("tests","devices") else "weighted")
    for q in (1,2,3):
        s,rows=sourcefile(f"data/ookla/territorial/chile_2026q{q}_communes.csv")
        for r in rows:
            for id,label,unit,field in quality:
                v=num(r[field]);w=num(r["tests"]) if id not in ("tests","devices") else None
                emit(id,cut(r["commune_code"]),f"2026Q{q}",v,s,network=r["network"],numerator=v*w if v is not None and w is not None else None,denominator=w)
    s,rows=sourcefile("data/ookla/territorial/chile_2025q4_vs_2026q1_communes.csv")
    for r in rows:
        for id,label,unit,field in quality:
            v=num(r.get("control_"+field));w=num(r.get("control_tests")) if id not in ("tests","devices") else None
            emit(id,cut(r["commune_code"]),"2025Q4",v,s,network=r["network"],numerator=v*w if v is not None and w is not None else None,denominator=w)
    if private:
        def rload(name):return sourcefile(name,True)
        s,rows=rload("siet_2025_variables_comunales.csv")
        for r in rows:
            c=cut(r["COD_COM"]);k=next(k for k in r if "PNDR" in k)
            territories[c]["pndr"]=r[k] or None
        metric("area","coverage","Superficie cubierta","%","superficie comunal","geometria nominal RNC","weighted","operator_technology")
        metric("pop","coverage","Poblacion potencialmente cubierta","%","personas tabuladas Censo 2024","estimacion por asignacion areal","ratio","operator_technology")
        metric("housing","coverage","Viviendas particulares potencialmente cubiertas","%","viviendas particulares tabuladas Censo 2024","estimacion por asignacion areal","ratio","operator_technology")
        s,rows=rload("cobertura_actual_4g_5g_matriz_completa.csv")
        area={}
        for r in rows:
            c=cut(r["codigo_comuna"]);o=r["operador"].lower();t=r["tecnologia"].lower();p=r["periodo_nominal"];v=num(r["superficie_cubierta_pct"])
            area[c,o,t]=v
            emit("area",c,p,v,s,o,t,method=r["metodo"],validation=r["estado"])
        area_source=s
        metric("pop_count","coverage","Personas potencialmente cubiertas (estimacion)","personas","personas tabuladas Censo 2024","asignacion areal; no recuento observado","sum","operator_technology")
        metric("housing_count","coverage","Viviendas particulares potencialmente cubiertas (estimacion)","viviendas","viviendas particulares tabuladas Censo 2024","asignacion areal; no recuento observado","sum","operator_technology")
        metric("area_4g_5g_gap","coverage","Brecha territorial 4G menos 5G","pp","superficie de la misma comuna","diferencia contemporanea de porcentajes; no diferencia de conjuntos","none","operator_technology")
        for c,o,t in area:
            if t!="4g":continue
            a,b=area.get((c,o,"4g")),area.get((c,o,"5g"))
            emit("area_4g_5g_gap",c,"2025-06",a-b if a is not None and b is not None else None,area_source,o,validation="derived_private")
        estimates={}; estimate_sources={}
        for t in ("4g","5g"):
            s,rows=rload(f"poblacion_{t}_operador_comunal.csv"); estimate_sources[t]=s
            for r in rows:
                c=cut(r["codigo_comuna"]);o=r["operador"].lower();p=r["periodo_nominal"];territories[c]["population"]=num(r["poblacion_oficial_ine"])
                for id,field,denfield in [("pop","poblacion_estimacion_area_pct","poblacion_tabulada"),("housing","viviendas_particulares_estimacion_area_pct","viviendas_particulares_tabuladas")]:
                    v,d=num(r[field]),num(r[denfield]);estimates[c,o,t,id]=v
                    emit(id,c,p,v,s,o,t,numerator=v*d/100 if v is not None and d is not None else None,denominator=d,method=r.get("metodo_geometria") or "original; asignacion areal")
                    emit(id+"_count",c,p,v*d/100 if v is not None and d is not None else None,s,o,t,validation="derived_private")
        metric("pop_area_gap","coverage","Diferencia cobertura poblacional - territorial","pp","universos distintos descritos por separado","diferencia descriptiva de tasas de cobertura; no personas","none","operator_technology")
        for (c,o,t),a in area.items():
            v=estimates.get((c,o,t,"pop"))
            emit("pop_area_gap",c,"2025-06",v-a if a is not None and v is not None else None,estimate_sources[t],o,t,validation="derived_private")
        for id,label,unit in [("union_area","Union territorial","%"),("all_area","Interseccion de las cuatro redes","%"),("complementarity","Complementariedad colectiva","pp"),("redundancy","Redundancia media dentro de la union","razon"),("union_pop","Poblacion tabulada cubierta por alguna red","%"),("union_housing","Viviendas particulares cubiertas por alguna red","%"),("no_union_area","Superficie sin interseccion con las cuatro capas","%"),("complementarity_pop","Complementariedad poblacional","pp"),("complementarity_housing","Complementariedad residencial","pp"),("redundancy_pop","Redundancia poblacional media","razon"),("redundancy_housing","Redundancia residencial media","razon")]:
            metric(id,"diversity",label,unit,"superficie o universo censal indicado","union/interseccion; derivado de matrices compatibles","none","technology")
        for t,filename,uk,ik in [("4g","union_4g_poblacion_comunal.csv","union_territorial_pct","interseccion_territorial_pct"),("5g","union_5g_original_comunal.csv","union_4_operadores_pct","interseccion_4_operadores_pct")]:
            s,rows=rload(filename)
            for r in rows:
                c=cut(r["codigo_comuna"]);p=r["periodo_nominal"];u=num(r[uk]);i=num(r[ik]);v=[area.get((c,o,t)) for o in ("claro","entel","movistar","wom")]
                emit("union_area",c,p,u,s,technology=t);emit("all_area",c,p,i,s,technology=t)
                emit("no_union_area",c,p,100-u if u is not None else None,s,technology=t,validation="derived_private")
                comparable=u is not None and None not in v
                emit("complementarity",c,p,u-max(v) if comparable else None,s,technology=t,validation="derived_private")
                emit("redundancy",c,p,sum(v)/u if comparable and u>0 else None,s,technology=t,validation="derived_private")
            s,rows=rload("union_4g_poblacion_comunal.csv" if t=="4g" else "union_5g_poblacion_avance_comunal.csv")
            for r in rows:
                c=cut(r["codigo_comuna"]);p=r["periodo_nominal"]
                for id,field,dfield in [("union_pop","poblacion_estimacion_area_pct","poblacion_tabulada"),("union_housing","viviendas_particulares_estimacion_area_pct","viviendas_particulares_tabuladas")]:
                    v,d=num(r[field]),num(r[dfield]);emit(id,c,p,v,s,technology=t,numerator=v*d/100 if v is not None and d is not None else None,denominator=d)
                    kind="pop" if id=="union_pop" else "housing"
                    xs=[estimates.get((c,o,t,kind)) for o in ("claro","entel","movistar","wom")]
                    comparable=v is not None and None not in xs
                    emit("complementarity_"+kind,c,p,v-max(xs) if comparable else None,s,technology=t,validation="derived_private")
                    emit("redundancy_"+kind,c,p,sum(xs)/v if comparable and v>0 else None,s,technology=t,validation="derived_private")
        # Same equal-area boundary used for 5G union and the pinned 4G vector clips.
        s,rows=rload("union_5g_original_comunal.csv")
        area_den={cut(r["codigo_comuna"]):num(r["superficie_comunal_km2"]) for r in rows}
        # Fill area numerators and denominators on the existing percentage facts.
        for row in facts["coverage"]+facts["diversity"]:
            if row["indicator"] not in ("area","union_area","all_area","no_union_area"):continue
            d=area_den.get(row["cut"]);v=row["value"]
            if v is not None and d is not None:
                row["denominator"]=d;row["numerator"]=v*d/100
        for id in ("area","union_area","all_area","no_union_area"):
            catalog[id]["aggregation"]="ratio"
        metric("covered_km2","coverage","Superficie cubierta estimada","km2","superficie comunal EPSG:6933","porcentaje por area comunal; no sumar operadores","sum","operator_technology")
        for (c,o,t),v in area.items():
            d=area_den.get(c)
            emit("covered_km2",c,"2025-06",v*d/100 if v is not None and d is not None else None,area_source,o,t,denominator=d,validation="derived_private")
        # INE denominators for all 346 CUT, including Antartica; no geometry fabricated.
        path="data/rnc/census-research/censo2024_reconciliacion_comunal.csv"
        b=gitblob(ROOT,RNC,path);s="rnc/census-research/censo2024_reconciliacion_comunal.csv"
        sources[s]={"version":RNC,"sha256":sha(b),"bytes":len(b),"publication":"review_required","url":f"https://github.com/selguetagodoy/techscope-chile/blob/{RNC}/{path}"}
        dem=records(b)
        for id,label,unit,field in [("population_official","Poblacion censada oficial","personas","poblacion_oficial_ine"),("population_tabulated","Poblacion tabulada analizada","personas","poblacion_tabulada"),("housing_tabulated","Viviendas particulares tabuladas","viviendas","viviendas_tabuladas"),("population_representation","Representacion censal de poblacion","%","poblacion_representacion_pct")]:
            metric(id,"demography",label,unit,"INE 2024; universo indicado","conciliacion comunal INE","ratio" if id=="population_representation" else "sum")
            for r in dem:
                c=cut(r["codigo_comuna"]);territories[c]["population"]=num(r["poblacion_oficial_ine"])
                emit(id,c,"2024",num(r[field]),s,numerator=num(r["poblacion_tabulada"]) if id=="population_representation" else None,denominator=num(r["poblacion_oficial_ine"]) if id=="population_representation" else None)
        # Historic source-layer grains stay separate, never splice nominal series automatically.
        s,rows=rload("cobertura_historica_original_por_capa.csv")
        metric("historical_layer_area","history","Cobertura territorial historica por capa","%","superficie comunal","geometria original; alcance no homologado","none","source_layer")
        for r in rows:
            layer=r["servicio"]+"/"+r["capa"]+" | "+r["nombre_capa_original"]
            emit("historical_layer_area",cut(r["codigo_comuna"]),r["periodo_catalogo"],num(r["superficie_cubierta_pct"]),s,network=layer,method=r["metodo"],validation="source_layer_not_homologated")
        s,rows=rload("upstream_commune_operator_linework.csv")
        metric("fixed_linework_km","fixed","Longitud de trazados por capa","km","segmentos de capa en comuna","linework recortado; no red unica, hogares pasados ni factibilidad","sum","source_layer")
        metric("fixed_linework_segments","fixed","Segmentos de origen intersectados","registros","segmentos de capa en comuna","no nodos ni trazados unicos; no sumar capas","none","source_layer")
        for r in rows:
            c=cut(r["comuna"]);o=r["operator"];layer=r["service_key"]+" | "+r["network_role"]
            emit("fixed_linework_km",c,"no acreditado",num(r["line_length_km"]),s,operator=o,network=layer)
            emit("fixed_linework_segments",c,"no acreditado",num(r["source_segments_intersecting"]),s,operator=o,network=layer)
        # Local pilot is optional, never part of a public build or Git artifact.
        pilot=os.environ.get("TECHSCOPE_OVERLAP_PILOT")
        if pilot:
            pp=Path(pilot).resolve()
            if pp.is_relative_to(ROOT.resolve()) or pp.is_relative_to(source.resolve()):raise ValueError("local research input only")
            b=pp.read_bytes();obj=json.loads(b);s="local/overlap-pilot.json"
            sources[s]={"version":"local-overlay-v1","sha256":sha(b),"bytes":len(b),"publication":"review_required","url":None,"original_portal":"https://rnc.subtel.gob.cl/","reuse_basis":None,"boundary_sha256":obj["boundary_sha256"],"source_sha256":obj["source_sha256"]}
            ref={(x["indicator"],x["cut"],x["technology"],x["operator"]):x["value"] for family in ("coverage","diversity") for x in facts[family]}
            for r in obj["rows"]:
                c=cut(r["cut"]);t=r["technology"];p=r["period"]
                if t=="4g_5g":
                    for kind in ("area","population_estimate","housing_estimate"):
                        vals=r.get(kind)
                        if vals is None:continue
                        d=r.get({"area":"area_km2","population_estimate":"population_denominator","housing_estimate":"housing_denominator"}[kind])
                        if kind=="area":d=area_den.get(c)
                        for k,v in vals.items():
                            id="cross_"+k if kind=="area" else "cross_"+kind+"_"+k
                            if id not in catalog:metric(id,"overlap","Coexistencia espacial "+kind+" "+k,"%","superficie o universo censal indicado","interseccion de uniones contemporaneas 4G y 5G; no transicion temporal","ratio","technology")
                            emit(id,c,p,v,s,technology=t,numerator=v*d/100 if d is not None else None,denominator=d,validation="partial_local")
                    for op,vals in r.get("operator_area",{}).items():
                        for k,v in vals.items():
                            id="cross_operator_area_"+k;d=area_den.get(c)
                            if id not in catalog:metric(id,"overlap","Coexistencia 4G/5G por operador "+k,"%","superficie comunal","interseccion contemporanea por operador; no transicion temporal","ratio","operator_technology")
                            emit(id,c,p,v,s,operator=op,technology=t,numerator=v*d/100 if d is not None else None,denominator=d,validation="partial_local")
                    continue
                for kind in ("area","population_estimate","housing_estimate"):
                    vals=r[kind]
                    if vals is None:continue
                    baseid={"area":"area","population_estimate":"pop","housing_estimate":"housing"}[kind]
                    unionid={"area":"union_area","population_estimate":"union_pop","housing_estimate":"union_housing"}[kind]
                    assert abs(vals["union"]-ref[unionid,c,t,None])<0.0002,(c,t,kind,"union")
                    for op in ("claro","entel","movistar","wom"):
                        assert abs(vals["individual_"+op]-ref[baseid,c,t,op])<0.0002,(c,t,kind,op)
                    for k,v in vals.items():
                        if k.startswith("individual_") or k=="union":continue
                        id="overlap_"+kind+"_"+k
                        if id not in catalog:metric(id,"overlap",kind+" | "+k,"%","superficie o unidades censales tabuladas","particiones geoespaciales; universo procesado parcial","ratio","technology")
                        d=r[{"area":"area_km2","population_estimate":"population_denominator","housing_estimate":"housing_denominator"}[kind]]
                        emit(id,c,p,v,s,technology=t,numerator=v*d/100,denominator=d,validation="partial_local")
        metric("stations","infrastructure","Registros de inventario (no sitios unicos)","registros","inventario STI o CRM separado","recuento de registros","sum","operator_technology")
        s,rows=rload("estaciones_long_2024_2025.csv")
        for r in rows:emit("stations",cut(r["codigo_comuna"]),r["periodo"],num(r["registros"]),s,operator=r["empresa_original"],technology=r["tecnologia"],network=r["inventario"])
        s,rows=rload("estaciones_tasa_registros_comunal.csv")
        metric("station_rate","infrastructure","Registros por 10.000 habitantes","tasa","registros por poblacion INE 2024","inventarios separados, no sitios unicos","ratio10000","technology")
        for r in rows:emit("station_rate",cut(r["codigo_comuna"]),r["periodo"],num(r["registros_por_10000_habitantes"]),s,technology=r["tecnologia"],network=r["inventario"],numerator=num(r["registros"]),denominator=num(r["poblacion_ine_2024"]))
    for key,item in sources.items():
        if key.startswith("rnc/"):
            item["original_portal"]="https://rnc.subtel.gob.cl/"
            item["reuse_basis"]=None
        elif "/ookla/" in key:
            item["original_portal"]="https://github.com/teamookla/ookla-open-data"
        else:
            item["original_portal"]="https://www.subtel.gob.cl/estudios-y-estadisticas/internet/" if "fixed_" in key else "https://censo2024.ine.gob.cl/resultados/"
    result={"territories":list(territories.values()),"indicators":catalog,"sources":sources,"facts":dict(facts),"mode":"private_research" if private else "existing_public_sources_only"}
    if private:
        from .territorial_typology import analyze
        result["typology"]=analyze(territories,facts)
        from .territorial_diagnostics import diagnostics
        result["diagnostics"]=diagnostics(territories,facts,result["typology"])
        from .territorial_multivariate import advanced
        result["multivariate"]=advanced(territories,facts,result["typology"])
        # Public-source aggregate research evidence, pinned separately from live data.
        evidence={}
        for name,file in (("residual","territorial-atlas-residual-moran.json"),("regional_cv","territorial-atlas-regional-cv.json"),("models","territorial-atlas-spatial-models.json")):
            item=json.loads((ROOT/"qa"/file).read_text(encoding="utf8"))
            if item.get("provenance",{}).get("cdi_commit")!="d371c94288ad5e5f40424fefa5abf6685dac9196":raise ValueError("Unexpected spatial evidence version")
            evidence[name]=item
        result["spatial_diagnostics"]=evidence
    return result
def export(source,dest,private=False):
    if private and (dest.resolve().is_relative_to(ROOT.resolve()) or dest.resolve().is_relative_to(source.resolve())):
        raise ValueError("Research preview must be outside repository trees")
    obj=model(source,private)
    dest.mkdir(parents=True,exist_ok=True)
    if not private:
        for existing in [*dest.glob("*.json"),*dest.glob("*.json.gz")]:
            if existing.name not in {"index.json",*(f+".json" for f in obj["facts"]),*(f+".json.gz" for f in obj["facts"])}:
                raise ValueError("Unexpected pre-existing artifact in public output: "+existing.name)
    for family,rows in obj["facts"].items():
        if not private and any(r["publication"]=="review_required" for r in rows):raise ValueError("Unapproved RNC data")
        (dest/(family+".json")).write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    index={k:v for k,v in obj.items() if k not in ("facts","typology","diagnostics","multivariate","spatial_diagnostics")}
    if private:
        for name in ("typology","diagnostics","multivariate","spatial_diagnostics"):
            payload=json.dumps(obj[name],ensure_ascii=False,separators=(",",":")).encode("utf8")
            (dest/(name+".json")).write_bytes(payload)
            index[name]={"path":name+".json","sha256":sha(payload),"publication":"review_required"}
    # Publish only small selector metadata at startup, not all family observations.
    index["series"]=[]
    seen_series=set()
    for family,rows in obj["facts"].items():
        for r in rows:
            if r["value"] is None:continue
            key=tuple(r[k] or "" for k in ("indicator","period","operator","technology","network"))
            if key in seen_series:continue
            seen_series.add(key)
            index["series"].append(dict(zip(("indicator","period","operator","technology","network"),key)))
    import gzip
    # Deterministic gzip for data on static hosts; original JSON remains fallback.
    for k in obj["facts"]:
        raw=(dest/(k+".json")).read_bytes()
        (dest/(k+".json.gz")).write_bytes(gzip.compress(raw,compresslevel=6,mtime=0))
    index["families"]={k:{"rows":len(v),"valid_rows":sum(x["value"] is not None for x in v),"communes_with_data":len({x["cut"] for x in v if x["value"] is not None}),"sha256":sha((dest/(k+".json")).read_bytes())} for k,v in obj["facts"].items()}
    for k,meta in index["families"].items():
        gz=dest/(k+".json.gz")
        meta["gzip"]={"bytes":gz.stat().st_size,"sha256":sha(gz.read_bytes())}
    (dest/"index.json").write_text(json.dumps(index,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    return index

def integrate(dest,source,private=False):
    import shutil
    # Never carry forward a stale public research warehouse into a fresh build.
    old=dest/"data/rnc"
    if old.exists():shutil.rmtree(old)
    target=dest/"data/territorial-atlas"
    if target.exists():shutil.rmtree(target)
    idx=export(source,target,private)
    base=Path(__file__).parent
    for suffix in ("js","css"):
        shutil.copyfile(base/("territorial_atlas."+suffix),dest/"assets"/("territorial-atlas."+suffix))
    loader=dest/"assets"/"territorial-atlas-loader.js"
    shutil.copyfile(base/"territorial_atlas_loader.js",loader)
    script_version=sha((dest/"assets"/"territorial-atlas.js").read_bytes())[:12]
    loader_version=sha(loader.read_bytes())[:12]
    html=(base/"territorial_atlas.html").read_text(encoding="utf8")
    html+=f'<link rel="stylesheet" href="assets/territorial-atlas.css"><script defer src="assets/territorial-atlas-loader.js?v={loader_version}" data-atlas-src="assets/territorial-atlas.js?v={script_version}"></script>'
    files=[{"path":p.relative_to(dest).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted([*target.glob("*.json"),*target.glob("*.json.gz")])]
    # Private preview is never suitable for Pages artifact or public indexing.
    return html,files
