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

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", type=Path, default=Path("site"))
    site = parser.parse_args().site
    count = 0
    for path in sorted(site.rglob("*.html")):
        rel = path.relative_to(site).as_posix()
        route = rel[:-len("index.html")] if rel.endswith("index.html") else rel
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
    tree.write(sitemap, encoding="utf-8", xml_declaration=True)
    print(f"Discovery metadata applied to {count} HTML pages.")

if __name__ == "__main__":
    main()
