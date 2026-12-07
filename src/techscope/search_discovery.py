"""Idempotent, stdlib-only SEO and machine-readable discovery for the published site."""
import argparse
import json
import re
from html import escape, unescape
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = "https://selguetagodoy.github.io/techscope-chile/"
NAME = "TechScope Chile"
HOME_TITLE = "TechScope Chile | Observatorio de regulación tecnológica y economía digital"
HOME_DESC = "Observatorio de regulación tecnológica en Chile: leyes, agenda legislativa, inteligencia artificial, datos personales, ciberseguridad, telecomunicaciones, economía digital y data centers."
TOPICS = {
    "ia-datos/": ("Inteligencia artificial y protección de datos personales en Chile", "Regulación de inteligencia artificial, privacidad y protección de datos personales en Chile."),
    "ciberseguridad/": ("Ciberseguridad y regulación en Chile", "Normativa, instituciones y seguimiento de ciberseguridad en Chile."),
    "data-centers/": ("Data centers en Chile: infraestructura, permisos y evaluación ambiental", "Seguimiento de centros de datos, infraestructura digital, permisos y evaluación ambiental en Chile."),
    "telecomunicaciones/": ("Telecomunicaciones en Chile: regulación y conectividad", "Seguimiento de normativa, políticas públicas, conectividad y telecomunicaciones en Chile."),
    "economia-digital/": ("Economía digital y regulación en Chile", "Seguimiento de mercados, políticas públicas y regulación de la economía digital en Chile."),
    "boletin-oficial/": ("Boletín Oficial: regulación tecnológica en Chile", "Selección documental del Diario Oficial de Chile, con enlaces a las publicaciones originales."),
    "calendario/": ("Calendario regulatorio y agenda legislativa digital de Chile", "Consultas públicas, plazos y agenda legislativa de regulación digital en Chile."),
}
EDITORIAL_CONTEXT = json.loads("{\"ia-datos/\":[\"¿Cómo seguir la regulación de inteligencia artificial y datos personales en Chile?\",\"El observatorio reúne iniciativas legislativas, actos administrativos y noticias atribuidas sobre inteligencia artificial y privacidad. Distingue el texto vigente, las disposiciones transitorias y las iniciativas en trámite.\",\"Consultar el estado de cada boletín en el Congreso y contrastar la Ley 21.719 con el texto actualizado de Ley Chile. Una indicación parlamentaria no equivale a una obligación vigente.\",[[\"Ley 21.719 (BCN)\",\"https://nuevo.leychile.cl/navegar?idNorma=1209272\"],[\"Cámara\",\"https://www.camara.cl/\"],[\"Senado\",\"https://www.senado.cl/\"]]],\"ciberseguridad/\":[\"¿Dónde consultar la regulación de ciberseguridad chilena?\",\"La Ley Marco de Ciberseguridad (21.663) establece el marco institucional y obligaciones en la materia. El seguimiento distingue normas, actos de implementación, instrucciones y proyectos.\",\"Revisar el instrumento original, la categoría de entidad afectada y su fecha de vigencia.\",[[\"Ley 21.663 (BCN)\",\"https://www.bcn.cl/leychile/navegar?idNorma=1202434\"],[\"Registro OIV de TechScope\",\"https://selguetagodoy.github.io/techscope-chile/oiv/\"]]],\"data-centers/\":[\"¿Dónde seguir los proyectos de data centers en Chile?\",\"La cartera de infraestructura digital debe leerse distinguiendo anuncios, proyectos ingresados a evaluación ambiental, resoluciones de calificación ambiental y proyectos en operación.\",\"Un ingreso al SEIA no implica aprobación ni inicio de operación. Para determinar el estado de un proyecto se debe revisar su expediente oficial.\",[[\"Servicio de Evaluación Ambiental\",\"https://www.sea.gob.cl/\"],[\"Comparador regional\",\"https://selguetagodoy.github.io/latin-america-digital-infrastructure/\"]]],\"telecomunicaciones/\":[\"¿Dónde consultar estadísticas y regulación de telecomunicaciones en Chile?\",\"El seguimiento reúne información regulatoria y estadísticas sectoriales de conectividad. Las series deben compararse considerando unidades, fecha de referencia, cobertura territorial y definiciones.\",\"Consultar publicaciones de SUBTEL y distinguir cobertura, accesos, suscripciones y mediciones de desempeño.\",[[\"SUBTEL\",\"https://www.subtel.gob.cl/\"],[\"Datos y atlas\",\"https://selguetagodoy.github.io/techscope-chile/datos/\"]]],\"economia-digital/\":[\"¿Cómo seguir la agenda de economía digital en Chile?\",\"El módulo reúne políticas públicas, iniciativas legales y decisiones administrativas relacionadas con mercados y servicios digitales.\",\"Identificar autoridad, instrumento, etapa de tramitación y destinatarios. Los anuncios de política y los textos legales tienen distinto valor jurídico.\",[[\"Ley Chile\",\"https://www.bcn.cl/leychile/\"],[\"Radar regulatorio\",\"https://selguetagodoy.github.io/techscope-chile/radar/\"]]],\"boletin-oficial/\":[\"¿Dónde encontrar publicaciones oficiales de regulación tecnológica?\",\"El boletín selecciona actos publicados por organismos competentes. Las fichas identifican institución, fecha y documento de origen.\",\"La fecha de publicación puede ser distinta de la entrada en vigencia. Consultar el instrumento original y sus disposiciones transitorias.\",[[\"Diario Oficial\",\"https://www.diariooficial.interior.gob.cl/\"],[\"Biblioteca\",\"https://selguetagodoy.github.io/techscope-chile/biblioteca/\"]]],\"calendario/\":[\"¿Cómo consultar la agenda legislativa y regulatoria digital?\",\"El calendario organiza sesiones, consultas y plazos vinculados con regulación tecnológica.\",\"Una citación puede cambiar y una sesión no acredita una votación. Confirmar horarios, tablas y resultados en el organismo responsable.\",[[\"Cámara\",\"https://www.camara.cl/\"],[\"Senado\",\"https://www.senado.cl/\"]]]}")
def add_editorial_context(html, route):
    if route not in EDITORIAL_CONTEXT or "</main>" not in html or 'id="topic-reading-guide"' in html:
        return html
    question, scope, method, sources = EDITORIAL_CONTEXT[route]
    links = "".join('<li><a href="'+escape(url,quote=True)+'">'+escape(label)+'</a></li>' for label,url in sources)
    section = '<section id="topic-reading-guide" class="sector-intro"><h2>'+escape(question)+'</h2><p>'+escape(scope)+'</p><h3>Cómo interpretar y verificar la información</h3><p>'+escape(method)+'</p><h3>Fuentes y recursos</h3><ul>'+links+'</ul><p>Observatorio independiente · Autor: <a href="https://selguetagodoy.github.io/">Sebastián Elgueta Godoy</a>. Consultar la fuente oficial para decisiones jurídicas.</p></section>'
    return html.replace("</main>",section+"</main>",1)

def tag_value(html, pattern, default=""):
    found = re.search(pattern, html, re.I | re.S)
    return unescape(found.group(1)).strip() if found else default

def put_meta(html, kind, key, value):
    pattern = rf'<meta\s+{kind}="{re.escape(key)}"[^>]*>'
    replacement = f'<meta {kind}="{key}" content="{escape(value, quote=True)}">'
    if re.search(pattern, html, re.I):
        return re.sub(pattern, lambda _: replacement, html, count=1, flags=re.I)
    return html.replace("</head>", replacement + "</head>", 1)

def enrich(html, route):
    if "</head>" not in html:
        return html
    title = tag_value(html, r"<title>(.*?)</title>", NAME)
    desc = tag_value(html, r'<meta name="description" content="([^"]*)"', title)
    canonical = BASE + route
    if route == "":
        title, desc = HOME_TITLE, HOME_DESC
        html = html.replace('<p class="hero-copy">Normas, dictámenes, consultas y publicaciones recientes, con fecha, organismo y fuente original.</p>', '<p class="hero-copy">Observatorio de regulación tecnológica y economía digital de Chile. Normas, proyectos, dictámenes, consultas y publicaciones sobre IA, datos personales, ciberseguridad, telecomunicaciones y data centers, con fecha, organismo y fuente original.</p>', 1)
    elif route in TOPICS:
        title, desc = TOPICS[route]
        title += " | " + NAME
    if route == "" or route in TOPICS:
        html = re.sub(r"<title>.*?</title>", lambda _: "<title>"+escape(title)+"</title>", html, count=1, flags=re.S)
    html = add_editorial_context(html, route)
    html = put_meta(html, "name", "description", desc)
    html = put_meta(html, "property", "og:title", title)
    html = put_meta(html, "property", "og:description", desc)
    html = put_meta(html, "property", "og:site_name", NAME)
    html = put_meta(html, "property", "og:locale", "es_CL")
    html = put_meta(html, "property", "og:type", "website")
    html = put_meta(html, "name", "twitter:title", title)
    html = put_meta(html, "name", "twitter:description", desc)
    if not re.search(r'<meta\s+name="robots"', html, re.I):
        html = put_meta(html, "name", "robots", "noindex,follow" if route == "buscar/" else "index,follow,max-image-preview:large,max-snippet:-1")
    person = {"@type":"Person", "@id":"https://selguetagodoy.github.io/#person", "name":"Sebastián Elgueta Godoy", "url":"https://selguetagodoy.github.io/"}
    website = {"@type":"WebSite", "@id":BASE+"#website", "name":NAME, "url":BASE, "inLanguage":"es-CL", "description":HOME_DESC, "creator":{"@id":person["@id"]}}
    page = {"@type":"WebPage" if route.startswith("registro/") or not route else "CollectionPage" if route in TOPICS or route in ("radar/","reportes/","biblioteca/") else "WebPage", "@id":canonical+"#webpage", "url":canonical, "name":title, "description":desc, "inLanguage":"es-CL", "isPartOf":{"@id":website["@id"]}}
    # A documentary record is not itself the official legal instrument.
    if route.startswith("registro/"):
        original = re.search(r'<a class="button document-primary" href="([^"]+)"', html)
        if original:
            page["citation"] = unescape(original.group(1))
    graph = {"@context":"https://schema.org", "@graph":[person, website, page]}
    payload = json.dumps(graph, ensure_ascii=False, separators=(",",":")).replace("<", "\\u003c")
    html = re.sub(r'<script id="techscope-discovery" type="application/ld\+json">.*?</script>', "", html, flags=re.S)
    return html.replace("</head>", '<script id="techscope-discovery" type="application/ld+json">'+payload+'</script></head>', 1)

BILINGUAL_GUIDE = json.loads("{\"repo\":\"techscope-chile\",\"path\":\"src/techscope/search_discovery.py\",\"brand\":\"TechScope Chile\",\"css\":\"assets/styles.css\",\"es\":[\"Guía de inteligencia regulatoria tecnológica en Chile\",\"TechScope Chile es un observatorio independiente creado por Sebastián Elgueta Godoy. Organiza información pública sobre legislación, decisiones administrativas, políticas digitales y mercados tecnológicos de Chile.\",\"Cómo utilizar el observatorio\",\"Consultar primero el radar y el calendario; abrir el registro permanente y verificar autoridad, fecha, estado y documento original. Distinguir proyectos en trámite, normas vigentes, consultas públicas y prensa atribuida. El observatorio no sustituye fuentes oficiales ni garantiza cobertura exhaustiva.\",\"Áreas de seguimiento\",\"Autor y metodología\"],\"en\":[\"Chile technology regulatory intelligence: a guide\",\"TechScope Chile is an independent observatory created by Sebastián Elgueta Godoy. It organizes public information on legislation, administrative decisions, digital policy and technology markets in Chile.\",\"How to use the observatory\",\"Start with the regulatory radar and calendar; open the permanent record and check the authority, date, status and original document. Distinguish pending bills, effective rules, public consultations and attributed news. The observatory does not replace official sources or guarantee comprehensive coverage.\",\"Monitoring areas\",\"Author and methodology\"],\"links\":[[\"ia-datos/\",\"Inteligencia artificial y datos personales\",\"Artificial intelligence and personal data\"],[\"ciberseguridad/\",\"Ciberseguridad y operadores de importancia vital\",\"Cybersecurity and operators of vital importance\"],[\"data-centers/\",\"Centros de datos e infraestructura digital\",\"Data centers and digital infrastructure\"],[\"telecomunicaciones/\",\"Telecomunicaciones y conectividad\",\"Telecommunications and connectivity\"],[\"economia-digital/\",\"Economía digital\",\"Digital economy\"],[\"radar/\",\"Radar y registros documentales\",\"Regulatory radar and documentary records\"],[\"calendario/\",\"Agenda legislativa y consultas\",\"Legislative agenda and consultations\"]],\"method\":\"metodologia/\"}")
def build_bilingual_guides(folder):
    cfg = BILINGUAL_GUIDE
    result = []
    for language, route, label_index in (("es-CL","guia/",1),("en","en/",2)):
        en = language == "en"
        title, intro, usage_title, usage, areas, credit = cfg["en" if en else "es"]
        url = BASE + route
        def e(value):
            return escape(value)
        links = "".join('<li><a href="'+e(BASE+item[0])+'">'+e(item[label_index])+'</a></li>' for item in cfg["links"])
        alternate = '<link rel="alternate" hreflang="es-CL" href="'+BASE+'guia/"><link rel="alternate" hreflang="en" href="'+BASE+'en/"><link rel="alternate" hreflang="x-default" href="'+BASE+'guia/">'
        graph = {"@context":"https://schema.org","@type":"WebPage","@id":url+"#webpage","url":url,"name":title,"description":intro,"inLanguage":language,"creator":{"@type":"Person","@id":"https://selguetagodoy.github.io/#person","name":"Sebastián Elgueta Godoy","url":"https://selguetagodoy.github.io/"},"isPartOf":{"@type":"WebSite","@id":BASE+"#website","name":cfg["brand"],"url":BASE}}
        document = '<!doctype html><html lang="'+language+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+' | '+e(cfg["brand"])+'</title><meta name="description" content="'+e(intro)+'"><meta name="robots" content="index,follow"><link rel="canonical" href="'+url+'">'+alternate+'<link rel="describedby" href="'+BASE+'llms.txt"><link rel="stylesheet" href="'+BASE+cfg["css"]+'"><script type="application/ld+json">'+json.dumps(graph,ensure_ascii=True).replace("<","\\u003c")+'</script></head><body><main class="wrap shell" style="max-width:900px;margin:2rem auto;padding:1.5rem"><nav aria-label="Language"><a href="'+BASE+'">'+e(cfg["brand"])+'</a> · <a href="'+BASE+'guia/" lang="es">Español</a> · <a href="'+BASE+'en/" lang="en">English</a></nav><h1>'+e(title)+'</h1><p>'+e(intro)+'</p><h2>'+e(usage_title)+'</h2><p>'+e(usage)+'</p><h2>'+e(areas)+'</h2><ul>'+links+'</ul><h2>'+e(credit)+'</h2><p><a href="https://selguetagodoy.github.io/">Sebastián Elgueta Godoy</a> · <a href="'+BASE+cfg["method"]+'">'+("Methodology (Spanish)" if en else "Metodología")+'</a> · <a href="'+BASE+'llms.txt">llms.txt</a></p><p>'+("The linked monitoring modules are currently in Spanish." if en else "Los módulos de seguimiento están disponibles en español.")+'</p></main></body></html>'
        target=folder/route/"index.html"
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(document,encoding="utf-8")
        result.append(url)
    home=folder/"index.html"
    content=home.read_text(encoding="utf-8")
    if 'id="bilingual-guide-nav"' not in content:
        content=content.replace("</main>",'<section id="bilingual-guide-nav"><p><a href="'+BASE+'guia/">Guía del observatorio</a> · <a href="'+BASE+'en/" lang="en">English guide</a></p></section></main>',1)
        home.write_text(content,encoding="utf-8")
    return result

DATASET_CATALOG = json.loads("{\"repo\":\"techscope-chile\",\"path\":\"src/techscope/search_discovery.py\",\"name\":\"TechScope Chile\",\"method\":\"metodologia/\",\"datasets\":[[\"regulacion-digital\",\"Registros de regulación y política digital de Chile\",\"Colección documental de normas, proyectos, actos administrativos y noticias atribuidas de interés tecnológico. Cobertura según fuentes y criterios editoriales; no equivale a un inventario exhaustivo de normativa vigente.\",\"records.json\",\"radar/\",[\"regulación digital\",\"legislación\",\"Chile\"]],[\"data-centers-seia\",\"Proyectos de centros de datos en el SEIA de Chile\",\"Expedientes ambientales de centros de datos identificados por el observatorio, con identificación del proyecto, titular, región y estado del expediente. El ingreso al SEIA no implica aprobación ni operación.\",\"data-centers-seia.json\",\"data-centers/\",[\"data centers\",\"SEIA\",\"evaluación ambiental\"]],[\"estadisticas-digitales\",\"Series estadísticas de telecomunicaciones y conectividad en Chile\",\"Indicadores compilados con unidades, frecuencia, nivel territorial y fuentes por serie. La cobertura y fecha de referencia dependen de cada indicador.\",\"statistics.json\",\"datos/\",[\"telecomunicaciones\",\"conectividad\",\"estadísticas\"]],[\"operadores-vitales\",\"Registro documental de operadores de importancia vital en Chile\",\"Compilación de operadores incluidos en resoluciones identificadas por el observatorio. Distingue etapas y registros repetidos; verificar cada resolución oficial.\",\"oiv-register.json\",\"oiv/\",[\"ciberseguridad\",\"operadores de importancia vital\"]],[\"reglamentos-contraloria\",\"Seguimiento de reglamentos en Contraloría General de la República\",\"Compilación de publicaciones sobre reglamentos en tramitación y retirados, con estado de las fuentes consultadas. No implica vigencia jurídica.\",\"cgr-regulations.json\",\"contraloria-reglamentos/\",[\"Contraloría\",\"reglamentos\"]]]}")
def build_dataset_catalog(folder):
    cfg=DATASET_CATALOG
    esc_text=escape
    base=BASE+"datasets/"
    person={"@type":"Person","@id":"https://selguetagodoy.github.io/#person","name":"Sebastián Elgueta Godoy","url":"https://selguetagodoy.github.io/"}
    entries=[]
    urls=[]
    def publish(route,title,desc,body,graph):
        url=BASE+route
        payload=json.dumps(graph,ensure_ascii=True).replace("<","\\u003c")
        doc='<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc_text(title)+' | '+esc_text(cfg["name"])+'</title><meta name="description" content="'+esc_text(desc)+'"><link rel="canonical" href="'+url+'"><link rel="stylesheet" href="'+BASE+'assets/styles.css"><script type="application/ld+json">'+payload+'</script></head><body><main class="wrap shell" style="max-width:900px;margin:2rem auto;padding:1.5rem"><nav><a href="'+BASE+'">'+esc_text(cfg["name"])+'</a> · <a href="'+base+'">Catálogo de datos</a></nav>'+body+'</main></body></html>'
        target=folder/route/"index.html"
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(doc,encoding="utf-8")
        urls.append(url)
    for slug,title,description,filename,section,keywords in cfg["datasets"]:
        file=folder/"data"/filename
        if not file.is_file():
            raise ValueError("Dataset distribution missing: "+str(file))
        url=base+slug+"/"
        distribution=BASE+"data/"+filename
        # Metadata describes the published compilation, not ownership of upstream data.
        dataset={"@type":"Dataset","@id":url+"#dataset","name":title,"description":description,"url":url,"inLanguage":"es-CL","keywords":keywords,"spatialCoverage":{"@type":"Place","name":"Chile"},"creator":person,"includedInDataCatalog":{"@id":base+"#catalog"},"distribution":{"@type":"DataDownload","contentUrl":distribution,"encodingFormat":"application/json","contentSize":str(file.stat().st_size)+" bytes"}}
        entries.append({"@id":dataset["@id"],"name":title,"url":url})
        graph={"@context":"https://schema.org","@graph":[dataset,{"@type":"DataCatalog","@id":base+"#catalog","name":"Catálogo de datos de "+cfg["name"],"url":base}]}
        body='<h1>'+esc_text(title)+'</h1><p>'+esc_text(description)+'</p><h2>Acceso y formato</h2><p><a href="'+distribution+'">Consultar archivo JSON</a> · '+str(file.stat().st_size)+' bytes.</p><p><a href="'+BASE+section+'">Explorar el módulo y sus fuentes</a> · <a href="'+BASE+cfg["method"]+'">Metodología</a></p><h2>Autoría y reutilización</h2><p>Compilación: <a href="https://selguetagodoy.github.io/">Sebastián Elgueta Godoy</a>. Citar esta ficha, la fecha de consulta y las fuentes originales identificadas en los datos. Verificar los términos de reutilización de cada fuente; no se declara una licencia común para los materiales de terceros.</p>'
        publish("datasets/"+slug+"/",title,description,body,graph)
    catalog={"@context":"https://schema.org","@type":"DataCatalog","@id":base+"#catalog","name":"Catálogo de datos de "+cfg["name"],"url":base,"creator":person,"dataset":entries}
    body='<h1>Catálogo de datos de '+esc_text(cfg["name"])+'</h1><p>Conjuntos documentales y estadísticos de acceso público, con fichas de alcance, distribución y procedencia.</p><ul>'+''.join('<li><a href="'+x["url"]+'">'+esc_text(x["name"])+'</a></li>' for x in entries)+'</ul><p><a href="'+BASE+cfg["method"]+'">Metodología y límites</a></p>'
    publish("datasets/","Catálogo de datos de "+cfg["name"],"Conjuntos de datos sobre regulación y políticas públicas en Chile.",body,catalog)
    home=folder/"index.html"
    content=home.read_text(encoding="utf-8")
    if 'id="dataset-catalog-link"' not in content:
        home.write_text(content.replace("</main>",'<section id="dataset-catalog-link"><p><a href="'+base+'">Catálogo de datos y archivos descargables</a></p></section></main>',1),encoding="utf-8")
    return urls


def build_communal_discovery(site):
    """Publish stable, indexable Censo 2024 profiles from the public dashboard CSV."""
    import csv
    import math
    from collections import defaultdict
    source = site/"conectividad/data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv"
    if not source.is_file():
        return []
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    codes = [str(int(r["comuna"])).zfill(5) for r in rows]
    if len(codes) != 346 or len(set(codes)) != 346:
        raise ValueError("Unexpected commune universe in public connectivity dataset")
    prefix = "conectividad/fichas/"
    base = BASE + prefix
    data_url = BASE+"conectividad/data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv"
    dictionary = BASE+"conectividad/data/metadata/communal_master_dictionary.csv"
    groups = defaultdict(list)
    urls = []
    def number(raw):
        try:
            v = float(raw)
            return v if math.isfinite(v) else None
        except (TypeError, ValueError):
            return None
    def fmt(v, digits=0):
        return f"{v:,.{digits}f}".replace(",", "@").replace(".", ",").replace("@", ".")
    def e(v):
        return escape(str(v), quote=True)
    def link(url, label):
        return '<a href="'+e(url)+'">'+e(label)+'</a>'
    def publish(route, title, desc, body):
        url = BASE+route
        graph = {"@context":"https://schema.org","@type":"WebPage","@id":url+"#webpage","url":url,"name":title,"description":desc,"inLanguage":"es-CL","isPartOf":{"@id":BASE+"#website"},"creator":{"@type":"Person","@id":"https://selguetagodoy.github.io/#person","name":"Sebastián Elgueta Godoy","url":"https://selguetagodoy.github.io/"}}
        document = '<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+' | TechScope Chile</title><meta name="description" content="'+e(desc)+'"><meta name="robots" content="index,follow"><link rel="canonical" href="'+e(url)+'"><link rel="stylesheet" href="'+BASE+'assets/styles.css"><script type="application/ld+json">'+json.dumps(graph,ensure_ascii=True).replace("<","\\u003c")+'</script></head><body><main class="wrap shell" style="max-width:960px;margin:2rem auto;padding:1.5rem"><nav aria-label="Ruta">'+link(BASE,"TechScope Chile")+' · '+link(BASE+"conectividad/","Conectividad")+' · '+link(base,"Fichas comunales")+'</nav>'+body+'</main></body></html>'
        target = site/route/"index.html"
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(document,encoding="utf-8")
        urls.append(url)
    for row,code in zip(rows,codes):
        name, region = row["comuna_nombre"], row["region_nombre"]
        households = number(row.get("hogares_total"))
        valid = number(row.get("hogares_validos_internet"))
        offline = number(row.get("hogares_sin_internet_n"))
        pct = number(row.get("hogares_sin_internet_pct"))
        cells = []
        if households is not None and households > 0:
            cells.append(("Hogares totales",fmt(households),"Censo 2024"))
        if valid is not None and valid > 0 and offline is not None and pct is not None and 0 <= offline <= valid and abs(100*offline/valid-pct)<0.011:
            cells.extend([("Hogares con respuesta válida de internet",fmt(valid),"Censo 2024"),("Hogares sin internet",fmt(offline),"Censo 2024"),("Hogares sin internet entre respuestas válidas",fmt(pct,2)+" %","Censo 2024")])
        else:
            pct = None
        for key,label in (("hogares_con_internet_fija_pct","Hogares con internet fija"),("hogares_con_internet_movil_pct","Hogares con internet móvil"),("hogares_con_computador_pct","Hogares con computador")):
            v = number(row.get(key))
            if v is not None and 0<=v<=100:
                cells.append((label,fmt(v,2)+" %","Censo 2024; denominador en diccionario"))
        if not cells:
            continue
        title = "Conectividad y brecha digital en "+name+", "+region
        summary = ("En "+name+", "+fmt(pct,2)+" % de los hogares con respuesta válida declaró no tener internet en el Censo 2024." if pct is not None else "Indicadores censales de conectividad de "+name+"; el porcentaje de hogares sin internet no está disponible o no supera la validación.")
        body = '<h1>'+e(title)+'</h1><p>'+e(summary)+'</p><p>Comuna '+e(code)+' · Provincia: '+e(row["provincia_nombre"])+' · Región: '+e(region)+'</p><h2>Indicadores de hogares</h2><table><thead><tr><th scope="col">Indicador</th><th scope="col">Valor</th><th scope="col">Fuente</th></tr></thead><tbody>'+''.join('<tr><th scope="row">'+e(k)+'</th><td>'+e(v)+'</td><td>'+e(s)+'</td></tr>' for k,v,s in cells)+'</tbody></table><h2>Interpretación y límites</h2><p>El acceso declarado por hogares no equivale a cobertura de redes, número de suscripciones ni velocidad observada. Los indicadores pueden tener denominadores diferentes; las categorías fija y móvil pueden coexistir. Los datos corresponden al Censo 2024, no a la situación actual de cada hogar. Los valores ausentes no se imputan.</p><h2>Fuentes y cita</h2><p>'+link("https://censo2024.ine.gob.cl/","INE · Censo 2024")+' · '+link(data_url,"Base comunal integrada (CSV)")+' · '+link(dictionary,"Diccionario de indicadores")+' · '+link(BASE+"conectividad/","Explorar dashboard")+'</p><p>Compilación y ficha: '+link("https://selguetagodoy.github.io/","Sebastián Elgueta Godoy")+'. Citar TechScope Chile, el código de comuna, Censo 2024 y fecha de consulta.</p>'
        route = prefix+code+"/"
        publish(route,title,summary,body)
        groups[region].append((name,BASE+route))
    if not groups:
        return []
    body = '<h1>Conectividad y brecha digital por comuna de Chile</h1><p>Fichas estáticas con datos del Censo 2024, organizadas por región. Consultar cada ficha para conocer la base y sus limitaciones.</p>'+''.join('<h2>'+e(region)+'</h2><ul>'+''.join('<li>'+link(url,name)+'</li>' for name,url in sorted(items))+'</ul>' for region,items in sorted(groups.items()))+'<p>'+link(data_url,"Base integrada")+' · '+link(dictionary,"Diccionario")+'</p>'
    publish(prefix,"Conectividad por comuna de Chile","Consulta fichas comunales de acceso a internet y brecha digital basadas en el Censo 2024.",body)
    home = site/"conectividad/index.html"
    if home.is_file():
        html = home.read_text(encoding="utf-8")
        if 'id="communal-seo-directory"' not in html:
            html = html.replace("</main>",'<section id="communal-seo-directory"><h2>Fichas comunales de conectividad</h2><p>'+link(base,"Consultar fichas por comuna y región")+'</p></section></main>',1)
            if 'id="communal-seo-directory"' not in html:
                html = html.replace("</body>",'<p id="communal-seo-directory">'+link(base,"Consultar fichas comunales")+'</p></body>',1)
            home.write_text(html,encoding="utf-8")
    guide = site/"llms.txt"
    if guide.is_file():
        content = guide.read_text(encoding="utf-8")
        if base not in content:
            guide.write_text(content+"\n- [Fichas comunales de conectividad (Censo 2024)]("+base+")\n",encoding="utf-8")
    print(f"Public communal discovery: {len(urls)-1} profiles and directory.")
    return urls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", type=Path, default=Path("site"))
    site = parser.parse_args().site
    count = 0
    for path in sorted(site.rglob("*.html")):
        rel = path.relative_to(site).as_posix()
        route = rel[:-len("index.html")] if rel.endswith("index.html") else rel
        if route in ("guia/","en/") or route.startswith(("datasets/","conectividad/fichas/")):
            continue
        before = path.read_text(encoding="utf-8")
        after = enrich(before, route)
        if after != before:
            path.write_text(after, encoding="utf-8")
        count += 1
    sitemap = site / "sitemap.xml"
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", ns)
    tree = ET.parse(sitemap)
    root = tree.getroot()
    for node in list(root):
        loc = node.find(f"{{{ns}}}loc")
        if loc is None or not loc.text:
            continue
        route = loc.text.removeprefix(BASE)
        if route == "buscar/":
            root.remove(node)
            continue
        # Do not advertise a build timestamp as a content change.
        if not route.startswith(("registro/", "reportes/")) or route == "reportes/":
            stamp = node.find(f"{{{ns}}}lastmod")
            if stamp is not None:
                node.remove(stamp)
    existing = {n.text for n in root.findall(f".//{{{ns}}}loc")}
    for url in build_bilingual_guides(site)+build_dataset_catalog(site)+build_communal_discovery(site):
        if url not in existing:
            ET.SubElement(ET.SubElement(root,f"{{{ns}}}url"),f"{{{ns}}}loc").text=url
    tree.write(sitemap, encoding="utf-8", xml_declaration=True)
    # Preserve public JSON URLs while offering explicit lossless gzip downloads.
    import gzip
    for name in ("records","search-index","statistics","sector-intelligence","oiv-register","digital-inclusion"):
        source=site/"data"/(name+".json")
        if not source.is_file():
            continue
        raw=source.read_bytes()
        if len(raw)<100_000:
            continue
        packed=gzip.compress(raw,compresslevel=6,mtime=0)
        assert gzip.decompress(packed)==raw
        source.with_suffix(".json.gz").write_bytes(packed)
        print(f"Download optimization {source.relative_to(site)}: {len(raw)} -> {len(packed)} bytes")

    print(f"Discovery metadata applied to {count} HTML pages.")

if __name__ == "__main__":
    main()
