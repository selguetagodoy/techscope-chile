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
