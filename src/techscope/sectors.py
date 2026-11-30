"""Sector views rebuilt from the same validated snapshot as the main portal."""
from .storage import DATA,SITE,atomic_text,read_json
from .editorial import normalized
from .static_pages import e,slug,BASE,date_label
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET

SECTORS=[
("data-centers","Data Centers","Infraestructura digital, evaluación ambiental y permisos",("data center","datacenter","centro de datos","centros de datos","infraestructura digital"),(),[("SEA · Buscador SEIA","https://seia.sea.gob.cl/busqueda/buscarProyecto.php"),("SEA · Criterio de evaluación de Data Centers","https://www.sea.gob.cl/documentacion/guias-y-criterios/criterio-de-evaluacion-en-el-seia-introduccion-proyectos-de-data"),("SEA · Entrada en vigencia del criterio (25-02-2026)","https://www.sea.gob.cl/noticias/entra-en-vigencia-el-criterio-de-evaluacion-en-el-seia-introduccion-proyectos-de-data"),("CEN · Integración de Data Centers (17-11-2026)","https://www.coordinador.cl/presentaciones/data-center-integration-in-the-national-electric-system/"),("CEN · Acceso abierto","https://accesoabierto.coordinador.cl/")]),
("telecomunicaciones","Telecomunicaciones","Conectividad, espectro, redes y servicios",("telecomunic","espectro","5g","6g","fibra","internet","portabilidad","conectividad","subtel"),("subtel-", "IT.NET.BBND","IT.CEL.","nic-cl-"),[("SUBTEL · Estadísticas de Internet","https://www.subtel.gob.cl/estudios-y-estadisticas/internet/"),("Estadísticas de portabilidad","https://www.portabilidadnumerica.cl/estadisticas-de-portabilidad/"),("NIC Chile · dominios .CL","https://www.nic.cl/estadisticas/crecimiento-detalle.html"),("TDLC · actuaciones","https://www.tdlc.cl/noticias/")]),
("ciberseguridad","Ciberseguridad","Obligaciones, normativa y consultas de seguridad digital",("ciberseguridad","autenticacion multifactor","mfa","incidente de seguridad","ley 21.663","seguridad de la informacion","autenticacion","alerta tecnica"),(),[("ANCI","https://anci.gob.cl/"),("Portal de reportes ANCI","https://portal.anci.gob.cl/")]),
("ia-datos","IA y datos personales","Inteligencia artificial, privacidad y regulación de datos",("inteligencia artificial","datos personales","identidad digital","algoritm","openai","elevenlabs","representacion sintetica"),(),[("Ministerio de Ciencia","https://minctci.gob.cl/noticias/"),("BCN · Ley Chile","https://www.bcn.cl/leychile/")]),
("economia-digital","Economía digital","Comercio, plataformas, competencia y exportaciones TIC",("plataforma","comercio digital","comercializacion digital","apple","competencia","fintech","fintec","finanzas abiertas","medios de pago","tarjetas de pago","comercio electronico","contenido digital","servicios digitales","exportacion","contenido digital"),("BX.GSR.CCIS.","TX.VAL.ICTG.","IT.NET.USER","bcch-online","nic-cl-"),[("Banco Mundial · WDI","https://data.worldbank.org/"),("FNE","https://www.fne.gob.cl/"),("Banco Central de Chile","https://www.bcentral.cl/"),("TDLC · noticias","https://www.tdlc.cl/noticias/"),("CMF · normativa en consulta","https://www.cmfchile.cl/portal/normativa/624/w4-propertyvalue-49317.html"),("SERNAC · circulares","https://www.sernac.cl/portal/618/w3-propertyvalue-21072.html"),("SII · normativa","https://www.sii.cl/normativa_legislacion/index_normativa_legislacion.html")])]
def num(v):return f"{v:,.1f}".replace(",","_").replace(".",",").replace("_",".").removesuffix(",0") if isinstance(v,(int,float)) else "No disponible"
def series_card(i):
    obs=[x for x in i.get("observations",[]) if isinstance(x.get("value"),(int,float))]
    if not obs:return ""
    values=[x["value"] for x in obs];lo=min(values);hi=max(values);span=hi-lo or 1
    points=" ".join(f"{5+j*290/max(1,len(values)-1):.2f},{55-(v-lo)*48/span:.2f}" for j,v in enumerate(values))
    rows="".join(f'<tr><td>{e(x["period"])}</td><td class="num">{e(num(x["value"]))}</td></tr>' for x in reversed(obs))
    return f'<article class="sector-series"><h3>{e(i["title"])}</h3><strong>{e(num(values[-1]))}</strong><p>{e(i.get("unit"))} · {e(obs[-1]["period"])}</p><svg viewBox="0 0 300 65" role="img" aria-label="Serie histórica de {e(i["title"])}"><polyline points="{points}" fill="none" stroke="#0B2545" stroke-width="2" vector-effect="non-scaling-stroke"/></svg><p class="data-note">{e(obs[0]["period"])} – {e(obs[-1]["period"])} · <a href="{e(i.get("source_url"))}">{e(i.get("source"))}</a></p><details><summary>Ver serie completa</summary><div class="sector-series-table"><table class="data-table"><thead><tr><th>Período</th><th>Valor</th></tr></thead><tbody>{rows}</tbody></table></div></details></article>'
def environmental_register():
    """Publish official e-SEIA rows independently from historical documentary evidence."""
    import csv,io
    from collections import Counter
    from .storage import atomic_json
    snapshot=read_json(DATA/"datasets/sea-e-seia-datacenters.json",{})
    rows=list({str(r["project_id"]):r for r in snapshot.get("items",[]) if r.get("project_id")}.values())
    rows.sort(key=lambda r:(r.get("date") or "",r.get("project_id") or ""),reverse=True)
    states=Counter(r.get("status") or "No informado" for r in rows)
    regions=Counter(r.get("region") or "No informado" for r in rows)
    atomic_json(SITE/"data/data-centers-seia.json",{"captured_at":snapshot.get("captured_at"),"item_count":len(rows),"states":dict(states),"regions":dict(regions),"items":rows,"method":snapshot.get("note")})
    fields=["project_id","title","owner","region","commune","presentation","status","date","date_basis","investment_usd","url","source_url"]
    output=io.StringIO()
    writer=csv.DictWriter(output,fieldnames=fields,extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        # Prevent formula interpretation in spreadsheets.
        writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v) for k,v in row.items()})
    atomic_text(SITE/"data/data-centers-seia.csv","\ufeff"+output.getvalue())
    metrics=" · ".join(f"{e(k)}: <strong>{n}</strong>" for k,n in sorted(states.items()))
    geography=" · ".join(f"{e(k)}: {n}" for k,n in sorted(regions.items()))
    table=''.join(f'<tr><td><a href="{e(r.get("url"))}">{e(r.get("title"))}</a><small>Expediente {e(r.get("project_id"))}</small></td><td>{e(r.get("owner"))}</td><td>{e(r.get("region"))}<small>{e(r.get("commune"))}</small></td><td>{e(r.get("status"))}<small>{e(r.get("presentation"))}</small></td><td>{e(r.get("date"))}<small>{e(r.get("date_basis"))}</small></td><td class="num">{e(num(r.get("investment_usd")))}</td></tr>' for r in rows)
    markup=f'<h2>Registro de expedientes e-SEIA</h2><p class="sector-summary"><strong>{len(rows)}</strong> expedientes únicos por identificador oficial · {metrics}</p><p>{geography}</p><p class="data-note">Fecha de captura: {e(snapshot.get("captured_at") or "Sin captura")} · Búsqueda por nombre, no exhaustiva. Inversión declarada, no ejecutada. El estado ambiental no acredita operación.</p><p><a class="quiet-button" href="../data/data-centers-seia.csv" download>Descargar CSV</a> <a class="quiet-button" href="../data/data-centers-seia.json" download>Descargar JSON</a></p><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto / expediente</th><th>Titular</th><th>Territorio</th><th>Estado ambiental</th><th>Fecha documental</th><th>Inversión declarada (USD)</th></tr></thead><tbody>{table}</tbody></table></div>'
    return rows,markup

def build_sectors(records,stats):
    base=BASE; urls=[]
    header='<header class="sector-header"><a class="sector-logo" href="../">TECHSCOPE CHILE</a><a href="../biblioteca/">Biblioteca normativa</a><a href="../obligaciones/">Obligaciones</a><a href="../oiv/">Registro OIV</a><a href="../calendario/">Calendario</a><a href="../radar/">Radar</a><a href="../datos/">Datos y territorio</a><a href="../reportes/">Reportes</a></header>'
    nav='<nav class="sector-nav" aria-label="Observatorios sectoriales">'+''.join(f'<a href="../{key}/">{e(name)}</a>' for key,name,*_ in SECTORS)+'</nav>'
    for key,name,desc,terms,prefixes,sources in SECTORS:
        relevant=[r for r in records if r.get("source_id")!="pisapapeles-rss" and (r.get("regulatory_sector")==key or any(t in normalized(r.get("title")) for t in terms))]
        relevant.sort(key=lambda r:r.get("published_at") or "",reverse=True)
        indicators=[i for i in stats.get("indicators",[]) if any(i["id"].startswith(x) for x in prefixes)]
        cards="".join(map(series_card,indicators))
        list_html="".join(f'<article class="sector-record" data-record data-type="{e(r.get("record_type"))}" data-date="{e(str(r.get("published_at") or "")[:10])}"><div class="data-note">{e(date_label(r))} · {e(r.get("organization"))}</div><h3><a href="../registro/{slug(r)}/">{e(r["title"])}</a></h3><p>{e(r.get("summary") or "")}</p><a href="{e(r["url"])}">Fuente original ↗</a></article>' for r in relevant)
        extra=""
        if key=="data-centers":
            official_projects,official_markup=environmental_register()
            projects=read_json(DATA/"curated/data_centers.json",[])
            auto_coeva=read_json(DATA/"datasets/sea-coeva-datacenters.json",{}).get("items",[])
            seen={(str(r.get("project_id") or ""),r.get("date")) for r in projects if r.get("project_id")}
            projects += [r for r in auto_coeva if (str(r.get("project_id") or ""),r.get("date")) not in seen]
            projects.sort(key=lambda r:r.get("date") or "",reverse=True)
            extra=official_markup+'<details class="sector-history"><summary>Hitos históricos complementarios · '+str(len(projects))+' registros</summary><p>Hitos históricos de evaluación, consultas de pertinencia y calificaciones. Pueden corresponder a expedientes del registro anterior; no se suman al total de proyectos.</p><div class="table-scroll"><table class="data-table"><thead><tr><th>Proyecto</th><th>Titular / región / comuna</th><th>Hito documentado</th><th>Fecha documental</th><th>Inversión declarada (USD)</th></tr></thead><tbody>'+''.join(f'<tr><td><a href="{e(r["url"])}">{e(r["title"])}</a></td><td>{e(r["owner"])}<small>{e(r.get("region"))}</small><small>{e(r.get("commune"))}</small></td><td>{e(r["milestone"])}<small>{e(r["note"])}</small>{('<small><a href="'+e(r.get("source_url"))+'">Fuente del hito ↗</a></small>') if r.get("source_url") else ""}</td><td>{e(r.get("date") or "Consultar expediente")}</td><td class="num">{e(num(r.get("investment_usd")))}</td></tr>' for r in projects)+'</tbody></table></div></details>'
        summary_metrics=(f'<strong>{len(official_projects)}</strong> expedientes e-SEIA únicos · <strong>{len(relevant)}</strong> documentos de actualidad'+(f' · <strong>{len(indicators)}</strong> series estadísticas' if indicators else '') if key=="data-centers" else f'<strong>{len(relevant)}</strong> documentos indexados'+(f' · <strong>{len(indicators)}</strong> series estadísticas disponibles' if indicators else ''))
        body=f'<main id="main" class="wrap sector-main"><div class="sector-intro"><div class="eyebrow">Observatorio sectorial</div><h1>{e(name)}</h1><p>{e(desc)}</p><div class="sector-summary">{summary_metrics}</div></div>'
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
            body+='<h2>Homologaciones y certificaciones</h2><p>Equipos de alcance reducido, Multibanda/SAE, protocolos SEC y permisos radioeléctricos.</p><div class="sector-links"><a href="../homologaciones/">Explorar observatorio técnico ↗</a></div>'
        if cards:body+='<h2>Indicadores oficiales</h2><div class="sector-grid">'+cards+'</div>'
        body+=extra+'<h2>Documentos y regulación</h2><div class="sector-filter"><label>Buscar <input id="sector-query" placeholder="Materia u organismo"></label><label>Tipo <select id="sector-type"><option value="">Todos</option><option value="norma">Norma</option><option value="proyecto">Proyecto</option><option value="consulta">Consulta</option><option value="noticia">Noticia</option></select></label><button id="sector-export" type="button" class="quiet-button">CSV de documentos</button><span id="sector-count" aria-live="polite"></span></div><div id="sector-records">'+(list_html or '<p>No hay documentos indexados en este ámbito; consulta las fuentes primarias.</p>')+'</div><h2>Fuentes primarias</h2><div class="sector-links">'+''.join(f'<a href="{e(url)}">{e(label)} ↗</a>' for label,url in sources)+'</div><p class="data-note">Selección automática por materia. Las fechas y estados corresponden a los documentos disponibles, no a revisión humana completa.</p></main>'
        title=f"{name} | TechScope Chile"
        atomic_text(SITE/key/"index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{base}{key}/"><meta property="og:title" content="{e(title)}"><meta property="og:url" content="{base}{key}/"><link rel="stylesheet" href="../assets/styles.css?v=uxfix0527"><script src="../assets/sector.js?v=master11" defer></script><script src="../assets/navigation.js?v=20261130-ux-search5" defer></script></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header}{nav}{body}</body></html>')
        urls.append(base+key+"/")
    # Censo territorial: persistent, directly shareable pages.
    territories=stats.get("territories",{})
    regions=territories.get("regions",[]);communes=territories.get("communes",[])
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
        atomic_text(SITE/path/"index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><link rel="canonical" href="{base}{path}"><meta property="og:title" content="{e(title)}"><meta property="og:url" content="{base}{path}"><link rel="stylesheet" href="../../assets/styles.css?v=20261128-ux9"></head><body><main class="wrap sector-main"><p><a href="../../datos/">← Datos y territorio</a> · <a href="../">Todas las regiones</a></p><div class="sector-intro"><div class="eyebrow">{label} · CUT {e(code)}</div><h1>{e(name)}</h1><p>Censo 2024 · conectividad de hogares</p></div><table class="data-table"><caption>Disponibilidad declarada de conexión a Internet</caption><thead><tr><th>Servicio</th><th>Hogares con servicio</th><th>Total de hogares</th><th>Porcentaje</th></tr></thead><tbody>{rows}</tbody></table><p class="data-note">Fuente: <a href="{e(territories.get("source_url"))}">INE · Censo 2024</a>. Las modalidades pueden coexistir en un hogar. No corresponde a cobertura de red ni a conexiones contratadas.</p>{links}</main></body></html>')
        urls.append(base+path)
    if regions:
        items="".join(f'<a href="{e(r["territory_code"])}/">{e(r["region"])}</a>' for r in regions)
        atomic_text(SITE/"territorio/index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fichas territoriales | TechScope Chile</title><link rel="stylesheet" href="../assets/styles.css?v=20261128-ux9"></head><body><main class="wrap sector-main"><a href="../datos/">← Datos y territorio</a><h1>Fichas regionales y comunales</h1><p>INE · Censo 2024 · {len(regions)} regiones y {len(communes)} comunas.</p><div class="sector-links">{items}</div></main></body></html>')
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
    root=ET.Element("urlset",xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in [base]+[base+k+"/" for k in ["radar","datos","licitaciones","reportes","fuentes"]]+urls+[base+"registro/"+slug(r)+"/" for r in records]:
        ET.SubElement(ET.SubElement(root,"url"),"loc").text=url
    atomic_text(SITE/"sitemap.xml",ET.tostring(root,encoding="unicode"))
    atomic_text(SITE/"robots.txt","User-agent: *\nAllow: /\nSitemap: "+base+"sitemap.xml\n")
