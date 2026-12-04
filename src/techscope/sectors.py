"""Sector views rebuilt from the same validated snapshot as the main portal."""
from .storage import DATA,SITE,atomic_text,atomic_json,read_json
from .editorial import normalized, editorial_eligible, ranked_editorial, publication_time
from .static_pages import e,slug,BASE,date_label,readable_date,editorial_title
from .navigation import header,nav
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET

from .sector_intelligence import build_snapshot, panel, business_record
SECTORS=[
("inteligencia-empresarial","Inteligencia empresarial","Inversiones, asociaciones y movimientos corporativos",("data center","telecomunic","tecnolog","digital","inteligencia artificial","fintech"),(),[("InvestChile","https://www.investchile.gob.cl/"),("FNE","https://www.fne.gob.cl/"),("CMF","https://www.cmfchile.cl/")]),
("data-centers","Data Centers","Infraestructura digital, evaluación ambiental y permisos",("data center","datacenter","centro de datos","centros de datos","infraestructura digital"),(),[("SEA · Buscador SEIA","https://seia.sea.gob.cl/busqueda/buscarProyecto.php"),("SEA · Criterio de evaluación de Data Centers","https://www.sea.gob.cl/documentacion/guias-y-criterios/criterio-de-evaluacion-en-el-seia-introduccion-proyectos-de-data"),("SEA · Entrada en vigencia del criterio (25-02-2026)","https://www.sea.gob.cl/noticias/entra-en-vigencia-el-criterio-de-evaluacion-en-el-seia-introduccion-proyectos-de-data"),("CEN · Integración de Data Centers (17-11-2026)","https://www.coordinador.cl/presentaciones/data-center-integration-in-the-national-electric-system/"),("CEN · Acceso abierto","https://accesoabierto.coordinador.cl/")]),
("telecomunicaciones","Telecomunicaciones","Conectividad, espectro, redes y servicios",("telecomunic","espectro","5g","6g","fibra","internet","portabilidad","conectividad","subtel"),("subtel-", "IT.NET.BBND","IT.CEL.","nic-cl-"),[("SUBTEL · Estadísticas de Internet","https://www.subtel.gob.cl/estudios-y-estadisticas/internet/"),("Estadísticas de portabilidad","https://www.portabilidadnumerica.cl/estadisticas-de-portabilidad/"),("NIC Chile · dominios .CL","https://www.nic.cl/estadisticas/crecimiento-detalle.html"),("TDLC · actuaciones","https://www.tdlc.cl/noticias/")]),
("ciberseguridad","Ciberseguridad","Obligaciones, normativa y consultas de seguridad digital",("ciberseguridad","autenticacion multifactor","mfa","incidente de seguridad","ley 21.663","seguridad de la informacion","autenticacion","alerta tecnica"),(),[("ANCI","https://anci.gob.cl/"),("Portal de reportes ANCI","https://portal.anci.gob.cl/")]),
("ia-datos","IA y datos personales","Inteligencia artificial, privacidad y regulación de datos",("inteligencia artificial","datos personales","identidad digital","algoritm","openai","elevenlabs","representacion sintetica"),(),[("Ministerio de Ciencia","https://minctci.gob.cl/noticias/"),("BCN · Ley Chile","https://www.bcn.cl/leychile/")]),
("economia-digital","Economía digital","Comercio, plataformas, competencia y exportaciones TIC",("plataforma","comercio digital","comercializacion digital","apple","competencia","fintech","fintec","finanzas abiertas","medios de pago","tarjetas de pago","comercio electronico","contenido digital","servicios digitales","exportacion","contenido digital"),("BX.GSR.CCIS.","TX.VAL.ICTG.","IT.NET.USER","bcch-online","nic-cl-"),[("Banco Mundial · WDI","https://data.worldbank.org/"),("FNE","https://www.fne.gob.cl/"),("Banco Central de Chile","https://www.bcentral.cl/"),("TDLC · noticias","https://www.tdlc.cl/noticias/"),("CMF · normativa en consulta","https://www.cmfchile.cl/portal/normativa/624/w4-propertyvalue-49317.html"),("SERNAC · circulares","https://www.sernac.cl/portal/618/w3-propertyvalue-21072.html"),("SII · normativa","https://www.sii.cl/normativa_legislacion/index_normativa_legislacion.html")])]
def num(v):return f"{v:,.1f}".replace(",","_").replace(".",",").replace("_",".").removesuffix(",0") if isinstance(v,(int,float)) else "No disponible"
def percent(v):return f"{v:,.1f}".replace(",","_").replace(".",",").replace("_",".") if isinstance(v,(int,float)) else "No disponible"
def series_card(i):
    obs=[x for x in i.get("observations",[]) if isinstance(x.get("value"),(int,float))]
    if not obs:return ""
    rows="".join(f'<tr><td>{e(x["period"])}</td><td class="num">{e(num(x["value"]))}</td></tr>' for x in reversed(obs))
    from .series import safe_id
    latest=num(obs[-1]["value"])
    unit=str(i.get("unit") or "")
    return f'<article class="sector-series"><h3>{e(i["title"])}</h3><strong>{e(latest)}</strong><p>{e(unit)} · {e(readable_date(obs[-1]["period"]))}</p><img class="series-svg" loading="lazy" decoding="async" src="../data/series/{e(safe_id(i["id"]))}.svg" alt="Gráfico de {e(i["title"])} con eje, período y fuente"><p class="data-note">{e(readable_date(obs[0]["period"]))} – {e(readable_date(obs[-1]["period"]))} · <a href="{e(i.get("source_url"))}">{e(i.get("source"))}</a></p><details><summary>Ver serie completa</summary><div class="sector-series-table"><table class="data-table"><thead><tr><th>Período</th><th>Valor</th></tr></thead><tbody>{rows}</tbody></table></div></details></article>'
def environmental_register():
    """Publish official e-SEIA rows independently from historical documentary evidence."""
    import csv,io
    from collections import Counter
    from .storage import atomic_json
    snapshot=read_json(DATA/"datasets/sea-e-seia-datacenters.json",{})
    rows=list({str(r["project_id"]):r for r in snapshot.get("items",[]) if r.get("project_id")}.values())
    for row in rows:
        row.setdefault("electrical_capacity_mw",None)
        row.setdefault("water_volume_m3",None)
        row.setdefault("water_source",None)
    rows.sort(key=lambda r:(r.get("date") or "",r.get("project_id") or ""),reverse=True)
    states=Counter(r.get("status") or "No informado" for r in rows)
    regions=Counter(r.get("region") or "No informado" for r in rows)
    atomic_json(SITE/"data/data-centers-seia.json",{"captured_at":snapshot.get("captured_at"),"item_count":len(rows),"states":dict(states),"regions":dict(regions),"items":rows,"method":snapshot.get("note")})
    fields=["project_id","title","owner","region","commune","presentation","status","date","date_basis","submitted_at","qualified_at","investment_usd","electrical_capacity_mw","water_volume_m3","water_source","url","source_url"]
    output=io.StringIO()
    writer=csv.DictWriter(output,fieldnames=fields,extrasaction="ignore",lineterminator="\n")
    writer.writeheader()
    for row in rows:
        # Prevent formula interpretation in spreadsheets.
        writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v) for k,v in row.items()})
    atomic_text(SITE/"data/data-centers-seia.csv","\ufeff"+output.getvalue())
    metrics=" · ".join(f"{e(k)}: <strong>{n}</strong>" for k,n in sorted(states.items()))
    geography=" · ".join(f"{e(k)}: {n}" for k,n in sorted(regions.items()))
    table=''.join(f'<tr><td><a href="{e(r.get("url"))}">{e(r.get("title"))}</a><small>Expediente {e(r.get("project_id"))}</small></td><td>{e(r.get("owner"))}</td><td>{e(r.get("region"))}<small>{e(r.get("commune"))}</small></td><td>{e(r.get("status"))}<small>{e(r.get("presentation"))}</small></td><td>Ingreso: {e(readable_date(r.get("submitted_at") or r.get("date")) if r.get("submitted_at") or r.get("date_basis")=="presentación" else "No informado")}<small>Calificación: {e(readable_date(r.get("qualified_at") or r.get("date")) if r.get("qualified_at") or r.get("date_basis")=="calificación" else "No informada")}</small></td><td class="num">{e(num(r.get("investment_usd")))}</td><td>{e(num(r.get("electrical_capacity_mw"))) if isinstance(r.get("electrical_capacity_mw"),(int,float)) else "No declarada en ficha estructurada"}</td><td>{(e(num(r.get("water_volume_m3"))+" m³")+(" · "+e(r.get("water_source")) if r.get("water_source") else "")) if isinstance(r.get("water_volume_m3"),(int,float)) else ("Volumen no declarado · fuente: "+e(r.get("water_source")) if r.get("water_source") else "No declarada en ficha estructurada")}</td></tr>' for r in rows)
    in_evaluation=[r for r in rows if any(x in normalized(r.get("status")) for x in ("evaluacion","calificacion","calificación"))]
    known_capacity=[r for r in in_evaluation if isinstance(r.get("electrical_capacity_mw"),(int,float))]
    evaluation_load=sum(r["electrical_capacity_mw"] for r in known_capacity) if known_capacity else None
    load_summary=(f'{num(evaluation_load)} MW en {len(known_capacity)} proyectos con capacidad declarada' if evaluation_load is not None else (f'No cuantificable: {len(in_evaluation)} expediente(s) en evaluación y sin capacidad declarada en la ficha estructurada' if in_evaluation else 'Sin expedientes clasificados en evaluación en esta muestra; el registro por nombre no es exhaustivo'))
    # Keep denominators and stages explicit; never infer realized investment or MW.
    investment_by_status={}
    for row in rows:
        bucket=investment_by_status.setdefault(row.get("status") or "No informado",{"count":0,"known":0,"usd":0})
        bucket["count"]+=1
        value=row.get("investment_usd")
        if isinstance(value,(int,float)) and value>=0:
            bucket["known"]+=1
            bucket["usd"]+=value
    investment_rows="".join(f'<tr><th scope="row">{e(status)}</th><td>{values["count"]}</td><td>{values["known"]}/{values["count"]}</td><td class="num">{e(num(values["usd"])) if values["known"] else "No informado"}</td></tr>' for status,values in sorted(investment_by_status.items()))
    known_power=sum(isinstance(r.get("electrical_capacity_mw"),(int,float)) for r in rows)
    known_water=sum(isinstance(r.get("water_volume_m3"),(int,float)) for r in rows)
    investment_summary=f'<section class="sector-latest" id="dc-inversion"><h2>Inversión declarada y cobertura de datos</h2><p class="data-note">Montos declarados en los expedientes ambientales de esta selección, no inversión ejecutada ni cartera comercial. Se agrupan por estado del expediente, sin sumar hitos históricos.</p><div class="table-scroll"><table class="data-table"><thead><tr><th scope="col">Estado ambiental</th><th scope="col">Expedientes</th><th scope="col">Con monto informado</th><th scope="col">Suma declarada (USD)</th></tr></thead><tbody>{investment_rows}</tbody></table></div><p class="data-note">Cobertura de variables: capacidad eléctrica {known_power}/{len(rows)} expedientes; volumen de agua {known_water}/{len(rows)}. Un campo faltante no equivale a cero. <a href="https://sig.sea.gob.cl/mapadeproyectos/">Fuente: SEA</a>.</p></section>'
    markup=investment_summary+f'<h2>Registro de expedientes e-SEIA</h2><p class="sector-summary"><strong>{len(rows)}</strong> expedientes únicos por identificador oficial · {metrics}</p><p>{geography}</p><p class="data-note"><strong>Capacidad declarada en evaluación:</strong> {e(load_summary)}. Suma solo valores disponibles en expedientes estructurados.</p><p class="data-note">Captura: {e(readable_date(snapshot.get("captured_at")) if snapshot.get("captured_at") else "Sin captura")}. La fecha corresponde al documento. Búsqueda por nombre, no exhaustiva; inversión declarada, no ejecutada.</p><p><a class="quiet-button" href="../data/data-centers-seia.csv" download>Descargar CSV</a> <a class="quiet-button" href="../data/data-centers-seia.json" download>Descargar JSON</a></p><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto / expediente</th><th>Titular</th><th>Territorio</th><th>Estado ambiental (RCA / SEIA)</th><th>Ingreso / calificación</th><th>Inversión declarada (USD)</th><th>Capacidad eléctrica (MW)</th><th>Agua (m³; fuente)</th></tr></thead><tbody>{table}</tbody></table></div><p class="data-note">La captura estructurada aún no contiene capacidad eléctrica, volumen ni fuente de agua. Por ello la carga acumulada en evaluación queda explícitamente sin cuantificar; no se presenta como cero. Se sumarán valores al validar su unidad y expediente de origen.</p>'
    return rows,markup

def _rings(feature):
    geometry=(feature or {}).get("geometry") or {}
    if geometry.get("type")=="Polygon":return geometry.get("coordinates",[])
    if geometry.get("type")=="MultiPolygon":return [ring for polygon in geometry.get("coordinates",[]) for ring in polygon]
    return []

def _shared_edges(feature):
    edges=set()
    for ring in _rings(feature):
        for a,b in zip(ring,ring[1:]):
            p=(round(float(a[0]),5),round(float(a[1]),5));q=(round(float(b[0]),5),round(float(b[1]),5))
            edges.add(tuple(sorted((p,q))))
    return edges

def _commune_neighbors(features,code):
    target=next((f for f in features if str(f.get("properties",{}).get("cut_com"))==str(code)),None)
    if not target:return []
    edges=_shared_edges(target);found=[]
    for feature in features:
        props=feature.get("properties",{})
        other=str(props.get("cut_com") or "")
        if other==str(code):continue
        shared=len(edges&_shared_edges(feature))
        if shared:found.append((shared,props.get("comuna") or "",other))
    return [code for _,_,code in sorted(found,key=lambda x:(-x[0],normalized(x[1])))[:6]]

def _neighbor_index(features):
    edges={}
    for feature in features:
        code=str(feature.get("properties",{}).get("cut_com") or "")
        if code:edges[code]=_shared_edges(feature)
    neighbors={code:[] for code in edges}
    feature_by_code={str(f.get("properties",{}).get("cut_com") or ""):f for f in features}
    codes=list(edges)
    for i,left in enumerate(codes):
        for right in codes[i+1:]:
            shared=len(edges[left]&edges[right])
            if shared:
                neighbors[left].append((shared,feature_by_code[right].get("properties",{}).get("comuna") or "",right))
                neighbors[right].append((shared,feature_by_code[left].get("properties",{}).get("comuna") or "",left))
    return {code:[code for _,_,code in sorted(rows,key=lambda x:(-x[0],normalized(x[1])))[:6]] for code,rows in neighbors.items()}

def _mini_map(features,code,neighbors,attribution,note=None):
    selected=str(code);shown={selected,*map(str,neighbors)}
    subset=[f for f in features if str(f.get("properties",{}).get("cut_com")) in shown]
    points=[point for feature in subset for ring in _rings(feature) for point in ring]
    if not points:return f'<figure class="commune-map commune-map-unavailable"><div role="img" aria-label="Cartografía comunal no disponible para {e(selected)}">Geometría comunal no disponible</div><figcaption>{e(attribution)}. {e(note or "Límites referenciales para visualización.")}</figcaption></figure>'
    center_lat=sum(float(p[1]) for p in points)/len(points);cosine=max(.1,__import__("math").cos(__import__("math").radians(center_lat)))
    xs=[float(p[0])*cosine for p in points];ys=[float(p[1]) for p in points]
    min_x,max_x,min_y,max_y=min(xs),max(xs),min(ys),max(ys);w,h=520,310;pad=18
    sx=(w-2*pad)/max(max_x-min_x,1e-8);sy=(h-2*pad)/max(max_y-min_y,1e-8);scale=min(sx,sy)
    extra_x=(w-2*pad-(max_x-min_x)*scale)/2;extra_y=(h-2*pad-(max_y-min_y)*scale)/2
    def xy(point):
        return (pad+extra_x+(float(point[0])*cosine-min_x)*scale,pad+extra_y+(max_y-float(point[1]))*scale)
    shapes=[]
    for feature in subset:
        props=feature.get("properties",{});is_selected=str(props.get("cut_com"))==selected
        paths=[]
        for ring in _rings(feature):
            paths.append(" ".join(("M" if i==0 else "L")+f"{xy(point)[0]:.1f},{xy(point)[1]:.1f}" for i,point in enumerate(ring))+" Z")
        shapes.append(f'<path d="{e(" ".join(paths))}" fill="{ "#0b746b" if is_selected else "#dce8e2" }" stroke="#ffffff" stroke-width="1.5" fill-rule="evenodd"><title>{e(props.get("comuna"))}</title></path>')
    return f'<figure class="commune-map"><svg viewBox="0 0 {w} {h}" role="img" aria-label="Mapa referencial de {e(selected)} y comunas colindantes">{"".join(shapes)}</svg><figcaption>{e(attribution)}. {e(note or "Límites referenciales para visualización.")}</figcaption></figure>'

def _commune_page(record,territories,features,seia_rows,neighbors_index=None):
    code=str(record.get("territory_code") or "");name=record.get("commune") or "";region_name=record.get("region") or ""
    region=next((r for r in territories.get("regions",[]) if str(r.get("region_code"))==str(record.get("region_code"))),{})
    national={}
    for service in ("fixed","mobile","satellite"):
        rows=[r.get("services",{}).get(service,{}) for r in territories.get("regions",[])]
        total=sum(int(x.get("total") or 0) for x in rows);yes=sum(int(x.get("yes") or 0) for x in rows)
        national[service]={"yes":yes,"total":total,"percent":100*yes/total if total else None}
    service_names=(("fixed","Internet fija"),("mobile","Internet móvil"),("satellite","Internet satelital"))
    comparison=[]
    for key,label in service_names:
        local=record.get("services",{}).get(key,{})
        regional=region.get("services",{}).get(key,{})
        country=national.get(key,{})
        gap=(local.get("percent")-regional.get("percent")) if isinstance(local.get("percent"),(int,float)) and isinstance(regional.get("percent"),(int,float)) else None
        comparison.append(f'<tr><th scope="row">{e(label)}</th><td>{percent(local.get("percent"))}%</td><td>{percent(regional.get("percent"))}%</td><td>{percent(country.get("percent"))}%</td><td>{("+" if gap is not None and gap>=0 else "")+percent(gap)+" pp" if gap is not None else "No disponible"}</td></tr>')
    neighbors=(neighbors_index or {}).get(code) or _commune_neighbors(features,code)
    commune_by_code={str(x.get("territory_code")):x for x in territories.get("communes",[])}
    neighbor_links=[f'<a href="../{e(n)}/">{e(commune_by_code[n].get("commune"))}</a>' for n in neighbors if n in commune_by_code]
    projects=[r for r in seia_rows if normalized(r.get("commune"))==normalized(name)]
    project_markup=''.join(f'<li><a href="{e(x.get("url"))}" target="_blank" rel="noopener noreferrer">{e(x.get("title"))}</a><span>{e(x.get("status"))} · {e(readable_date(x.get("date")))}</span></li>' for x in projects)
    description=f"Conectividad de hogares en {name}, {region_name}: comparación con su región y Chile según el Censo 2024, referencia territorial y expedientes ambientales identificados."
    title=f"{name} · Conectividad y expedientes | TechScope Chile"
    map_config=read_json(SITE.parent/"config/map.json",{})
    map_html=_mini_map(features,code,neighbors,map_config.get("attribution") or "Cartografía referencial",map_config.get("note"))
    project_section=f'<section class="commune-section"><h2>Expedientes ambientales identificados</h2><p>{len(projects)} coincidencia(s) por comuna en la captura e-SEIA. La búsqueda no es exhaustiva; la ficha no acredita que un proyecto esté operativo.</p><ul class="commune-projects">{project_markup or "<li>Sin coincidencias en la captura actual.</li>"}</ul><a href="../../data-centers/">Abrir el registro e-SEIA de Data Centers →</a></section>'
    neighbor_section='<section class="commune-section"><h2>Comunas colindantes</h2><div class="sector-links">'+(''.join(neighbor_links) if neighbor_links else '<span>No se identificaron polígonos colindantes en la cartografía simplificada.</span>')+'</div></section>'
    body=(f'<main id="main" class="wrap commune-main"><nav class="breadcrumb" aria-label="Ruta"><a href="../../">Inicio</a> / <a href="../">Fichas territoriales</a> / {e(region_name)}</nav>'
          f'<div class="commune-heading"><p class="eyebrow">CENSO 2024 · CUT {e(code)}</p><h1>{e(name)}</h1><p>{e(region_name)} · Hogares que declaran acceso a servicios de Internet.</p></div>'
          f'<div class="commune-overview"><div><h2>Conectividad de hogares</h2><p>Porcentaje de hogares que declaran cada servicio; las modalidades pueden coexistir.</p><div class="table-scroll"><table class="data-table commune-comparison"><thead><tr><th>Servicio</th><th>{e(name)}</th><th>{e(region_name)}</th><th>Chile</th><th>Brecha regional</th></tr></thead><tbody>{"".join(comparison)}</tbody></table></div><p class="footnote">Fuente: <a href="{e(territories.get("source_url"))}">INE · Censo 2024</a>. No representa cobertura de red ni conexiones contratadas.</p></div>{map_html}</div>{project_section}{neighbor_section}</main>')
    return f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{BASE}territorio/{e(code)}/"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:image" content="{BASE}assets/og/data.png"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{BASE}assets/og/data.png"><link rel="stylesheet" href="../../assets/styles.css?v=20261130-audit4"><link rel="stylesheet" href="../../assets/fonts.css"><link rel="icon" type="image/svg+xml" href="../../assets/brand.svg"><script src="../../assets/navigation.js?v=20261130-audit4" defer></script></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header("../../","territorio")}{body}<footer class="page-footer identity-footer"><div><strong>TechScope Chile · Inteligencia regulatoria digital</strong><p>Datos públicos con trazabilidad documental. Sebastián Elgueta Godoy.</p></div><a href="../../fuentes/">Fuentes y metodología</a></footer></body></html>'

def _telecom_markup():
    data=read_json(DATA/"curated/telecom_dashboard.json",{})
    source=data.get("market_source_url") or "https://www.subtel.gob.cl/estudios-y-estadisticas/informes-sectoriales-anuales/"
    market=[]
    for segment in data.get("market_segments",[]):
        shares=segment.get("shares",[])
        hhi=sum(float(x.get("share") or 0)**2 for x in shares)
        rows="".join(f'<tr><td>{e(x.get("operator"))}</td><td class="num">{percent(x.get("share"))}%</td></tr>' for x in sorted(shares,key=lambda x:-float(x.get("share") or 0)))
        market.append(f'<article class="telecom-panel"><h3>{e(segment.get("label"))}</h3><p class="data-note">Participación de mercado · {e(segment.get("period"))}</p><div class="table-scroll"><table class="data-table"><thead><tr><th>Operador</th><th>Participación</th></tr></thead><tbody>{rows}</tbody></table></div><p class="data-note">HHI aproximado: <strong>{hhi:,.0f}</strong> puntos, calculado sobre porcentajes publicados redondeados. No corresponde a un indicador publicado por SUBTEL.</p></article>')
    spectrum_rows="".join(f'<tr><th scope="row">{e(x.get("band"))}</th><td>{e(x.get("assignments"))}</td><td>{e(x.get("note"))}</td></tr>' for x in data.get("spectrum",[]))
    fdt_rows="".join(f'<tr><th scope="row">{e(x.get("project"))}</th><td>{e(x.get("status"))}</td><td>{e(x.get("period"))}</td><td><a href="{e(x.get("url"))}">Fuente oficial ↗</a></td></tr>' for x in data.get("fdt_projects",[]))
    portability=data.get("portability",{})
    net_rows="".join(f'<tr><td>{e(x.get("operator"))}</td><td class="num">{e(num(x.get("net_portability")))}</td></tr>' for x in portability.get("operators",[]))
    release = read_json(DATA / "curated/subtel_release.json", {})
    latest = ""
    if release:
        period = release["period"]
        pts = release["monthly_points"]
        mobile = release["mobile_technology"]
        homes = release["households_fixed_pct"]
        traffic = release["rolling_traffic_eb"]
        metrics = (
            ("Internet fija", num(pts["subtel-fixed-internet"]["value"]), "conexiones"),
            ("Fibra óptica", num(pts["subtel-fiber"]["value"]), "conexiones fijas FTTx"),
            ("Internet móvil 5G", num(mobile["5g"]), "conexiones"),
            ("Internet móvil 4G", num(mobile["4g"]), "conexiones"),
            ("Hogares con Internet fijo", percent(homes["national"]) + "%", "estimación SUBTEL"),
            ("Brecha urbana y rural", percent(homes["urban"]) + "% / " + percent(homes["rural"]) + "%", "hogares"),
            ("Tráfico fijo", format(traffic["fixed"][period], ".4f").rstrip("0").replace(".", ",") + " EB", "12 meses acumulados"),
            ("Tráfico móvil", format(traffic["mobile"][period], ".4f").rstrip("0").replace(".", ",") + " EB", "12 meses acumulados"),
        )
        updated_rows = "".join(f'<tr><th scope="row">{e(label)}</th><td>{e(value)}</td><td>{e(basis)}</td></tr>' for label,value,basis in metrics)
        latest = (f'<section class="telecom-observatory"><h2>Estadísticas SUBTEL · septiembre 2026</h2>'
                  f'<div class="table-scroll"><table class="data-table"><thead><tr><th>Indicador</th><th>Dato</th><th>Unidad o base</th></tr></thead><tbody>{updated_rows}</tbody></table></div>'
                  f'<p class="data-note">Informe publicado el 2 de diciembre de 2026. El tráfico abarca octubre de 2025 a septiembre de 2026. Las planillas mensuales enlazadas por SUBTEL se mantienen separadas y no se estiman sus meses faltantes.</p>'
                  f'<p class="data-note"><a href="{e(release["source_url"])}">SUBTEL · Informe del tercer trimestre de 2026 ↗</a></p></section>')
    ookla_q3 = "<section class=\"telecom-observatory\"><h2>Desempeño de redes · Ookla Q3 2026</h2><div class=\"table-scroll\"><table class=\"data-table\"><thead><tr><th>Red</th><th>Descarga Mbps</th><th>Subida Mbps</th><th>Latencia ms</th><th>Tests</th></tr></thead><tbody><tr><th>Fija</th><td>422,733</td><td>364,356</td><td>9,281</td><td>637.455</td></tr><tr><th>Móvil</th><td>90,920</td><td>20,343</td><td>36,679</td><td>137.207</td></tr></tbody></table></div><p>Variación trimestral de descarga: fija +0,40%; móvil −4,63%. Promedios de tiles ponderados por tests, no medianas ni cobertura de hogares.</p><p><a href=\"https://github.com/selguetagodoy/Ookla/tree/main/data/q3-2026\">Descargar bases, rankings y comparaciones Q3</a> · <a href=\"https://github.com/selguetagodoy/Chile-Digital-Inclusion/tree/main/data/ookla\">Tiles originales filtrados para Chile</a> · <a href=\"https://github.com/selguetagodoy/Chile-Digital-Inclusion/tree/main/data/subtel_sector_series\">Series SUBTEL a septiembre</a>.</p><p class=\"data-note\">Fuente: <a href=\"https://github.com/teamookla/ookla-open-data\">Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps</a> (CC BY-NC-SA 4.0). Análisis: Sebastián Elgueta Godoy.</p></section>"
    return (latest + ookla_q3 + f'<section class="telecom-observatory"><h2>Mercado y competencia</h2><p>Participaciones reportadas por SUBTEL para el primer semestre de 2026. El HHI se calcula con esos porcentajes redondeados.</p><div class="telecom-grid">{"".join(market)}</div>'
            f'<p class="data-note"><a href="{e(source)}">SUBTEL · Informe del primer semestre de 2026 ↗</a></p></section>'
            f'<section class="telecom-observatory"><h2>Espectro y asignaciones</h2><p>Asignaciones de concursos 5G y espectro concesionado informados por SUBTEL. La situación jurídica puede cambiar; revisar la concesión y actos posteriores.</p><div class="table-scroll"><table class="data-table"><thead><tr><th>Banda</th><th>Operadores / bloques</th><th>Seguimiento</th></tr></thead><tbody>{spectrum_rows}</tbody></table></div><p class="data-note"><a href="{e(data.get("spectrum_source_url"))}">SUBTEL · Consulta para tercer concurso 5G y antecedentes de asignación ↗</a></p></section>'
            f'<section class="telecom-observatory"><h2>Portabilidad y movilidad competitiva</h2><p>{e(portability.get("summary"))}</p><div class="table-scroll"><table class="data-table"><thead><tr><th>Compañía</th><th>Saldo neto</th></tr></thead><tbody>{net_rows}</tbody></table></div><p class="data-note"><a href="{e(portability.get("source_url"))}">SUBTEL · informe mensual de portabilidad ↗</a>. Se muestran los mayores saldos positivos y negativos informados; no es el total de operadores. El saldo neto no equivale a participación de mercado.</p></section>'
            f'<section class="telecom-observatory"><h2>FDT, FON, FOA y compromisos de cobertura</h2><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto / obligación</th><th>Estado informado</th><th>Período del dato</th><th>Fuente</th></tr></thead><tbody>{fdt_rows}</tbody></table></div><p class="data-note">La ficha enlaza los informes trimestrales del FDT y los hitos con fecha. La Ley 21.678 reconoce Internet como servicio público; su implementación regulatoria se sigue por actos publicados, no por estimaciones.</p><div class="sector-links"><a href="https://www.subtel.gob.cl/internet-como-servicio-publico/">Ley de Internet como Servicio Público</a><a href="https://www.subtel.gob.cl/quienes-somos/divisiones-2/fondo-de-desarrollo-de-las-telecomunicaciones/detalle-de-proyectos-por-region/">Proyectos FDT por región</a></div></section>')

def _pipeline_markup():
    doc=read_json(SITE/"data/pipeline_normativo.json",{});items=doc.get("items",[])
    rows=[]
    for item in items:
        stage=item.get("status") or "Tramitación no verificada"
        rows.append(f'<tr><td><strong>{e(item.get("bulletin"))}</strong><small>{e(item.get("title"))}</small></td><td>{e(stage)}</td><td>{e(item.get("urgency") or "No publicada en el registro consultado")}</td><td>{e(item.get("committee") or "No verificada")}</td><td>{e(item.get("next_milestone") or "No publicado")}</td><td><a href="{e(item.get("url"))}">Expediente oficial ↗</a><small>Verificado: {e(readable_date(item.get("verified_on") or item.get("date")))}</small></td></tr>')
    return f'<section class="legislative-pipeline"><h2>Pipeline legislativo digital</h2><p>Etapa, urgencia, comisión y siguiente hito según la ficha disponible. Los campos no confirmados se declaran como tales.</p><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto</th><th>Etapa</th><th>Urgencia</th><th>Comisión</th><th>Próximo hito</th><th>Fuente y verificación</th></tr></thead><tbody>{"".join(rows) or "<tr><td colspan=6>No hay proyectos con estado verificado.</td></tr>"}</tbody></table></div><p class="data-note">{e(doc.get("method"))}</p></section>'

def build_sectors(records,stats):
    build_snapshot(records,stats)
    base=BASE; urls=[]
    title_overrides=read_json(DATA.parent/"data/curated/editorial_titles.json",{})
    header='<header class="sector-header"><a class="sector-logo" href="../">TECHSCOPE CHILE</a><a href="../biblioteca/">Biblioteca normativa</a><a href="../obligaciones/">Obligaciones</a><a href="../oiv/">Registro OIV</a><a href="../calendario/">Calendario</a><a href="../radar/">Radar</a><a href="../datos/">Datos y territorio</a><a href="../reportes/">Reportes</a></header>'
    nav='<nav class="sector-nav" aria-label="Observatorios sectoriales">'+''.join(f'<a href="../{key}/">{e(name)}</a>' for key,name,*_ in SECTORS)+'</nav>'
    for key,name,desc,terms,prefixes,sources in SECTORS:
        relevant=[r for r in records if (r.get("regulatory_sector")==key or any(t in normalized(r.get("title")) for t in terms))]
        if key=="inteligencia-empresarial":
            from .editorial import ranked_editorial
            relevant=ranked_editorial([r for r in records if business_record(r)],datetime.now(timezone.utc))
        relevant.sort(key=lambda r:r.get("published_at") or "",reverse=True)
        indicators=[i for i in stats.get("indicators",[]) if any(i["id"].startswith(x) for x in prefixes)]
        cards="".join(map(series_card,indicators))
        def official_title_markup(r):
            return '<small class="official-title">T\u00edtulo oficial: '+e(r.get("title"))+"</small>" if editorial_title(r,title_overrides)!=r.get("title") else ""
        from .storage import atomic_json
        # The first page is lean; search and export use the complete sector snapshot.
        archive_items=[{"slug":slug(r),"title":editorial_title(r,title_overrides),"official_title":r.get("title"),"type":r.get("record_type"),"date":str(r.get("published_at") or "")[:10],"date_label":date_label(r),"organization":r.get("organization"),"summary":r.get("summary") or "","url":r.get("url")} for r in relevant]
        atomic_json(SITE/"data"/("sector-"+key+".json"),{"sector":key,"count":len(archive_items),"items":archive_items})
        visible_relevant=relevant[:30]
        list_html="".join(f'<article class="sector-record" data-record data-type="{e(r.get("record_type"))}" data-date="{e(str(r.get("published_at") or "")[:10])}"><div class="data-note">{e(date_label(r))} · {e(r.get("organization"))}</div><h3><a href="../registro/{slug(r)}/">{e(editorial_title(r,title_overrides))}</a></h3>{official_title_markup(r)}<p>{e(r.get("summary") or "")}</p><a href="{e(r["url"])}">Fuente original ↗</a></article>' for r in visible_relevant)
        more_records=f'<p class="data-note">Vista inicial: {len(visible_relevant)} de {len(relevant)} documentos. Los filtros y la exportación consultan el archivo sectorial completo. <a href="../data/sector-{key}.json" download>Descargar archivo JSON</a></p>' if len(relevant)>len(visible_relevant) else ""
        extra=""
        if key=="data-centers":
            official_projects,official_markup=environmental_register()
            projects=read_json(DATA/"curated/data_centers.json",[])
            auto_coeva=read_json(DATA/"datasets/sea-coeva-datacenters.json",{}).get("items",[])
            seen={(str(r.get("project_id") or ""),r.get("date")) for r in projects if r.get("project_id")}
            projects += [r for r in auto_coeva if (str(r.get("project_id") or ""),r.get("date")) not in seen]
            projects.sort(key=lambda r:r.get("date") or "",reverse=True)
            def milestone_source(r):
                return '<small><a href="'+e(r.get("source_url"))+'">Fuente del hito \u2197</a></small>' if r.get("source_url") else ""
            pertinences=[r for r in projects if r.get("pertinence_id")]
            pertinences.sort(key=lambda r:r.get("submitted_at") or "",reverse=True)
            atomic_json(SITE/"data/data-centers-pertinencias.json",{"coverage":"Selección documental no exhaustiva; fuentes secundarias identificadas; no equivale a expedientes DIA/EIA.","items":pertinences,"item_count":len(pertinences)})
            pertinence_rows="".join(f'<tr><td><a href="{e(r["url"])}">{e(r["title"])}</a><small>{e(r["pertinence_id"])}</small></td><td>{e(r["owner"])}<small>{e(r.get("commune"))} · {e(r.get("region"))}</small></td><td>{e(r["submitted_at"])}</td><td>{e(r.get("response_at") or "Pendiente / no verificada")}</td><td>{e(r["pertinence_status"])}<small>{e(r["note"])}</small>{milestone_source(r)}</td><td class="num">{e(num(r.get("investment_usd")))}</td></tr>' for r in pertinences)
            pertinence_markup=f'<section class="sector-latest" id="dc-pertinencias"><h2>Consultas de pertinencia de ingreso al SEIA</h2><p class="data-note">{len(pertinences)} consultas identificadas. No son ingresos DIA/EIA ni RCA. Los montos no se suman al registro e-SEIA; las fuentes secundarias se identifican en cada ficha. Cobertura selectiva.</p><p><a class="quiet-button" href="../data/data-centers-pertinencias.json" download>Descargar JSON</a></p><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto / consulta</th><th>Titular / territorio</th><th>Presentación</th><th>Respuesta</th><th>Estado / fuente</th><th>Inversión (USD)</th></tr></thead><tbody>{pertinence_rows}</tbody></table></div></section>'
            projects=[r for r in projects if not r.get("pertinence_id")]
            extra=pertinence_markup+official_markup+'<details class="sector-history"><summary>Hitos históricos complementarios · '+str(len(projects))+' registros</summary><p>Hitos históricos de evaluación, consultas de pertinencia y calificaciones. Pueden corresponder a expedientes del registro anterior; no se suman al total de proyectos.</p><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto</th><th>Titular / región / comuna</th><th>Hito documentado</th><th>Fecha documental</th><th>Inversión declarada (USD)</th></tr></thead><tbody>'+''.join(f'<tr><td><a href="{e(r["url"])}">{e(r["title"])}</a></td><td>{e(r["owner"])}<small>{e(r.get("region"))}</small><small>{e(r.get("commune"))}</small></td><td>{e(r["milestone"])}<small>{e(r["note"])}</small>{milestone_source(r)}</td><td>{e(readable_date(r.get("date")) if r.get("date") else "Consultar expediente")}</td><td class="num">{e(num(r.get("investment_usd")))}</td></tr>' for r in projects)+'</tbody></table></div></details>'
        summary_metrics=(f'<strong>{len(official_projects)}</strong> expedientes e-SEIA únicos · <strong>{len(relevant)}</strong> documentos de actualidad'+(f' · <strong>{len(indicators)}</strong> series estadísticas' if indicators else '') if key=="data-centers" else f'<strong>{len(relevant)}</strong> documentos indexados · <strong>{len(indicators)}</strong> series estadísticas disponibles')
        body=f'<main id="main" class="wrap sector-main premium-sector" data-observatory="{e(key)}"><div class="sector-intro"><div class="eyebrow">Observatorio sectorial</div><h1>{e(name)}</h1><p>{e(desc)}</p><div class="sector-summary">{summary_metrics}</div></div>'
        now=datetime.now(timezone.utc)
        recent=ranked_editorial([r for r in relevant if editorial_eligible(r) and (stamp:=publication_time(r)) and now-timedelta(days=14)<=stamp<=now],now)[:4]
        body+='<nav class="sector-local-nav" aria-label="Explorar este observatorio"><a href="#sector-latest">Actualidad</a><a href="#intel-heading">Indicadores</a><a href="#sector-agenda">Agenda</a><a href="#sector-archive">Archivo documental</a><a href="../dashboard/">Dashboard ejecutivo</a></nav>'
        body+='<section id="sector-latest" class="sector-latest"><h2 id="sector-latest-heading">Actualidad del observatorio</h2><p class="data-note">Novedades verificables de los últimos 14 días. Prensa atribuida, distinta de los actos oficiales.</p><div class="weekly-list">'+("".join(f'<article class="weekly-card"><p class="weekly-meta">{e(date_label(r))} | {e(r.get("organization"))} | {"Prensa atribuida" if r.get("editorial_status")=="attributed_media" else "Fuente documental"}</p><h3><a href="../registro/{slug(r)}/">{e(editorial_title(r,title_overrides))}</a></h3></article>' for r in recent) or '<p class="empty-state">No se incorporaron novedades verificables en los últimos 14 días. Consulta el archivo.</p>')+'</div></section>'
        from .monthly_events import sector_agenda_html
        body+=sector_agenda_html(key)
        body+=panel(key)
        framework=[x for x in read_json(DATA/"curated/regulatory_framework.json",[]) if x["sector"]==key]
        if framework:
            body+='<h2>Marco regulatorio y obligaciones</h2><p class="data-note">Ficha de orientación documental · última revisión de referencias: '+e(max(x["verified_on"] for x in framework))+'. La aplicabilidad y vigencia individual deben contrastarse con la fuente.</p><div class="reg-framework">'+''.join(f'<article class="sector-record reg-item"><div class="data-note">{e(x["kind"])} · {e(x["authority"])}</div><h3>{e(x["id"])} · {e(x["title"])}</h3><p><strong>{e(x["status"])}</strong></p><p><strong>Ámbito:</strong> {e(x["scope"])}</p><p>{e(x["summary"])}</p>'+f'<a href="{e(x["url"])}">Fuente oficial ↗</a></article>' for x in framework)+'</div>'
            if key=="economia-digital":
                body+='<h2>Fuentes estadísticas especializadas</h2><div class="sector-links"><a href="https://www.bcentral.cl/web/banco-central/areas/estadisticas/estadisticas-experimentales/ivocm">Banco Central · IVOCM</a><a href="https://www.ine.gob.cl/estadisticas-por-tema/comercio-y-servicios">INE · comercio y servicios</a><a href="https://www.sii.cl/estadisticas/empresas.htm">SII · estadísticas de empresas</a><a href="https://data-explorer.oecd.org/">OCDE · Data Explorer</a></div>'
        if framework:
            deadlines=[x for x in framework if x.get("deadline")]
            if deadlines:
                body+='<h2>Calendario de implementación y consultas</h2><div class="table-scroll"><table class="data-table reg-calendar"><thead><tr><th>Fecha de referencia</th><th>Hito</th><th>Estado</th></tr></thead><tbody>'+''.join(f'<tr><td class="mono">{e(x["deadline"])}</td><td><a href="{e(x["url"])}">{e(x["title"])}</a></td><td>{e(x["status"])}</td></tr>' for x in sorted(deadlines,key=lambda x:x["deadline"]))+'</tbody></table></div><p class="data-note">Las fechas calculadas y los plazos de propuestas se identifican expresamente. No implican cumplimiento o aprobación.</p>'
        if key == "telecomunicaciones":
            body+=_telecom_markup()
            body+='<h2>Homologaciones y certificaciones</h2><p>Equipos de alcance reducido, Multibanda/SAE, protocolos SEC y permisos radioeléctricos.</p><div class="sector-links"><a href="../homologaciones/">Explorar observatorio técnico ↗</a></div>'
        if key in {"ia-datos","economia-digital","ciberseguridad","telecomunicaciones"}:
            body+=_pipeline_markup()
        if cards:body+='<h2>Indicadores oficiales</h2><div class="sector-grid">'+cards+'</div>'
        body+=extra+'<h2 id="sector-archive">Documentos y regulación</h2><div class="sector-filter"><label>Buscar <input id="sector-query" placeholder="Materia u organismo"></label><label>Tipo <select id="sector-type"><option value="">Todos</option><option value="norma">Norma</option><option value="proyecto">Proyecto</option><option value="consulta">Consulta</option><option value="noticia">Noticia</option><option value="votacion">Votación</option><option value="indicacion">Indicación</option><option value="informe_legislativo">Informe legislativo</option><option value="alerta">Alerta técnica</option></select></label><button id="sector-export" type="button" class="quiet-button">CSV de documentos</button><span id="sector-count" aria-live="polite"></span></div><div id="sector-records" data-archive-url="../data/sector-'+key+'.json">'+(list_html or '<p>No hay documentos indexados en este ámbito; consulta las fuentes primarias.</p>')+'</div>'+more_records+'<h2 id="sector-sources">Fuentes primarias</h2><div class="sector-links">'+''.join(f'<a href="{e(url)}">{e(label)} ↗</a>' for label,url in sources)+'</div><p class="data-note">Selección automática por materia. Las fechas y estados corresponden a los documentos disponibles, no a revisión humana completa.</p></main>'
        title=f"{name} | TechScope Chile"
        section_image="data" if key in {"data-centers","telecomunicaciones"} else "sector"
        atomic_text(SITE/key/"index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{base}{key}/"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{base}{key}/"><meta property="og:image" content="{base}assets/og/{section_image}.png"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{base}assets/og/{section_image}.png"><link rel="stylesheet" href="../assets/styles.css?v=20261130-audit4"><link rel="stylesheet" href="../assets/fonts.css"><link rel="stylesheet" href="../assets/sector-intelligence.css?v=20261130-premiumsector3"><script src="../assets/sector-intelligence.js?v=20261130-premiumsector3" defer></script><script src="../assets/sector.js?v=archivo-completo1" defer></script><script src="../assets/navigation.js?v=20261130-audit4" defer></script></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header}{nav}{body}<footer class="page-footer identity-footer"><a href="../fuentes/">Fuentes y metodología</a><a href="../reportes/">Reportes</a></footer></body></html>')
        urls.append(base+key+"/")
    # Censo territorial: persistent, directly shareable pages.
    territories=stats.get("territories",{})
    regions=territories.get("regions",[]);communes=territories.get("communes",[])
    geo=read_json(SITE/"data/territories.geojson",{})
    features=geo.get("features",[])
    map_config=read_json(SITE.parent/"config/map.json",{})
    seia_rows=read_json(SITE/"data/data-centers-seia.json",{}).get("items",[])
    neighbors_index=_neighbor_index(features) if features and communes else {}
    for r in regions+communes:
        code=str(r.get("territory_code") or "")
        if not code.isdigit():continue
        name=r.get("commune") or r.get("region")
        label="Comuna" if r.get("commune") else "Región"
        path="territorio/"+code+"/"
        rows="".join(f'<tr><th scope="row">{e(service)}</th><td class="num">{num(r.get("services",{}).get(k,{}).get("yes"))}</td><td class="num">{num(r.get("services",{}).get(k,{}).get("total"))}</td><td class="num">{num(r.get("services",{}).get(k,{}).get("percent"))}%</td></tr>' for k,service in (("fixed","Internet fija"),("mobile","Internet móvil"),("satellite","Internet satelital")))
        children=[c for c in communes if c.get("region_code")==r.get("region_code")] if label=="Región" else []
        links='<h2>Comunas</h2><div class="sector-links">'+''.join(f'<a href="../{e(c["territory_code"])}/">{e(c["commune"])}</a>' for c in children)+'</div>' if children else f'<p><a href="../{e(r["region_code"])}/">Ver región de {e(r["region"])}</a></p>'
        title=name+" · Censo 2024 | TechScope Chile"
        if label=="Comuna":
            atomic_text(SITE/path/"index.html",_commune_page(r,territories,features,seia_rows,neighbors_index))
            urls.append(base+path)
            continue
        atomic_text(SITE/path/"index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><link rel="canonical" href="{base}{path}"><meta property="og:title" content="{e(title)}"><meta property="og:url" content="{base}{path}"><link rel="stylesheet" href="../../assets/styles.css?v=20261130-audit4"></head><body><main class="wrap sector-main"><p><a href="../../datos/">← Datos y territorio</a> · <a href="../">Todas las regiones</a></p><div class="sector-intro"><div class="eyebrow">{label} · CUT {e(code)}</div><h1>{e(name)}</h1><p>Censo 2024 · conectividad de hogares</p></div><table class="data-table"><caption>Disponibilidad declarada de conexión a Internet</caption><thead><tr><th>Servicio</th><th>Hogares con servicio</th><th>Total de hogares</th><th>Porcentaje</th></tr></thead><tbody>{rows}</tbody></table><p class="data-note">Fuente: <a href="{e(territories.get("source_url"))}">INE · Censo 2024</a>. Las modalidades pueden coexistir en un hogar. No corresponde a cobertura de red ni a conexiones contratadas.</p>{links}</main></body></html>')
        urls.append(base+path)
    if regions:
        items="".join(f'<a href="{e(r["territory_code"])}/">{e(r["region"])}</a>' for r in regions)
        atomic_text(SITE/"territorio/index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fichas territoriales | TechScope Chile</title><link rel="stylesheet" href="../assets/styles.css?v=20261130-audit4"></head><body><main class="wrap sector-main"><a href="../datos/">← Datos y territorio</a><h1>Fichas regionales y comunales</h1><p>INE · Censo 2024 · {len(regions)} regiones y {len(communes)} comunas.</p><div class="sector-links">{items}</div></main></body></html>')
        urls.append(base+"territorio/")
    # Static link to the independent comparison tool.
    urls.append(base+"comparador/")
    # Public calendar; all-day dates, calculated dates explicitly marked.
    deadlines=read_json(SITE/"data/deadlines.json",{}).get("items",[])
    def ical(s):return str(s or "").replace(chr(92),chr(92)*2).replace(";","\\;").replace(",","\\,").replace("\n","\\n").replace("\r","")
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//TechScope Chile//Plazos regulatorios//ES","CALSCALE:GREGORIAN"]
    today = datetime.now(ZoneInfo("America/Santiago")).date().isoformat()
    for r in deadlines:
        raw_date = str(r.get("closing_date") or "")[:10]
        if raw_date < today or str(r.get("status") or "").casefold() in {"cerrada", "cerrado", "vencida", "vencido", "cancelada", "cancelado"}:
            continue
        date=raw_date.replace("-","")
        if len(date)!=8:continue
        lines+=["BEGIN:VEVENT","UID:"+ical(r["id"])+"@techscope-chile","DTSTAMP:"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),"DTSTART;VALUE=DATE:"+date,"SUMMARY:"+ical(r["title"]+(" (fecha calculada)" if r.get("date_basis")=="calculated" else "")),"DESCRIPTION:"+ical(r.get("evidence")),"URL:"+ical(r.get("url")),"END:VEVENT"]
    atomic_text(SITE/"plazos.ics","\r\n".join(lines+["END:VCALENDAR",""]))
    ET.register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
    root=ET.Element("{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")
    for url in [base]+[base+k+"/" for k in ["radar","datos","licitaciones","reportes","fuentes"]]+urls+[base+"registro/"+slug(r)+"/" for r in records]:
        ET.SubElement(ET.SubElement(root,"{http://www.sitemaps.org/schemas/sitemap/0.9}url"),"{http://www.sitemaps.org/schemas/sitemap/0.9}loc").text=url
    atomic_text(SITE/"sitemap.xml",ET.tostring(root,encoding="unicode"))
    atomic_text(SITE/"robots.txt","User-agent: *\nAllow: /\nSitemap: "+base+"sitemap.xml\n")
