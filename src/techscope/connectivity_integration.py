"""Publish the existing connectivity dashboard as a native TechScope route."""
from pathlib import Path
import argparse
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

BASE = "https://selguetagodoy.github.io/techscope-chile/"
ROUTE = "conectividad/"
FILES = (
    "assets/dashboard.js", "assets/dashboard.css", "assets/connectivity-trends.js",
    "geo/chile_communes.geojson",
    "data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv",
    "data/communal_master/chile_digital_inclusion_communes_2026.csv",
    "data/subtel_sector_2026/sector_snapshot_2026q3.csv",
    "data/subtel_longitudinal/subtel_internet_use_by_age_2025.csv",
    "data/economics/telecom_financials_2024_2026.csv",
    "data/economics/README.md",
    "data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv",
    "data/ookla/chile_2024q1_2026q3_longitudinal.csv",
    "data/ookla/territorial/chile_2026q3_communes.csv",
)
def read(p):
    return p.read_text(encoding="utf-8")

def write(p, text):
    p.write_text(text, encoding="utf-8")

def build(site, source):
    required = ("index.html",) + FILES
    missing = [p for p in required if not (source/p).is_file()]
    if missing:
        raise RuntimeError("Missing upstream connectivity files: " + ", ".join(missing))
    dest = site/ROUTE
    dest.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = dest/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source/name, target)
    html = read(source/"index.html")
    # Ensure the Leaflet CSS is accepted; the map must not expand to tile dimensions.
    html = html.replace("sha256-p4NxAoJBhIINfQ3ynxNVZB9cfE0q4Jm9MZQnMDJ7G3s=", "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=")
    if "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" not in html:
        raise RuntimeError("Unexpected Leaflet stylesheet integrity")
    html = html.replace('<html lang="es">', '<html lang="es-CL">')
    html = re.sub(r'<title>.*?</title>', '<title>Conectividad e infraestructura digital | TechScope Chile</title>', html, count=1)
    html = re.sub(r'<link[^>]+rel="canonical"[^>]*>', '', html)
    html = html.replace('</head>', '<link rel="canonical" href="'+BASE+ROUTE+'">\n</head>', 1)
    brand = '<header class="ts-native-header"><a class="ts-native-brand" href="'+BASE+'"><img src="'+BASE+'assets/brand.svg" width="38" height="38" alt=""><span><strong>TECHSCOPE CHILE</strong><small>INTELIGENCIA REGULATORIA DIGITAL</small></span></a><nav aria-label="Navegación TechScope"><a href="'+BASE+'">Inicio</a><a href="'+BASE+'telecomunicaciones/">Telecomunicaciones</a><a href="'+BASE+'datos/">Estadísticas y Atlas</a><a href="'+BASE+ROUTE+'" aria-current="page">Conectividad</a></nav></header>'
    html = html.replace('<body>', '<body>\n'+brand, 1)
    html = re.sub(r'<a class="platform-back"[^>]*>.*?</a>', '', html, count=1)
    html = html.replace('</main>', '<footer class="footer-note"><p>TechScope Chile · Investigación y datos abiertos por <a href="https://selguetagodoy.github.io/">Sebastián Elgueta Godoy</a>. <a href="https://github.com/selguetagodoy/Chile-Digital-Inclusion">Repositorio científico, metodología y versiones citables.</a></p></footer></main>', 1)
    write(dest/"index.html", html)
    css = dest/"assets/dashboard.css"
    write(css, read(css)+'''
.ts-native-header{display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;padding:14px clamp(16px,4vw,56px);border-bottom:1px solid #dfe3e8;background:#fff}.ts-native-brand{display:flex;align-items:center;gap:12px;color:#17354a;text-decoration:none}.ts-native-brand strong,.ts-native-brand small{display:block}.ts-native-brand small{font-size:10px;letter-spacing:.06em;color:#526b79}.ts-native-header nav{display:flex;flex-wrap:wrap;gap:16px}.ts-native-header nav a{font-size:13px;font-weight:650;color:#17354a;text-decoration:none}.ts-native-header nav a[aria-current]{text-decoration:underline;text-underline-offset:5px}.ts-native-header a:focus-visible{outline:3px solid #187c83;outline-offset:3px}@media(max-width:620px){.ts-native-header nav{gap:12px}}
''')
    link = '<a href="'+BASE+ROUTE+'">Conectividad y 5G</a>'
    updated = 0
    for p in site.rglob("*.html"):
        if dest in p.parents:
            continue
        h = read(p)
        if 'id="main-nav"' not in h or link in h:
            continue
        nav = re.search(r'<nav\b[^>]*id="main-nav"[^>]*>[\s\S]*?</nav>', h)
        if not nav:
            continue
        n = nav.group()
        amended = re.sub(r'(<a\b[^>]*>Estadísticas y Atlas</a>)', r'\1'+link, n, count=1)
        if n != amended:
            write(p, h[:nav.start()]+amended+h[nav.end():])
            updated += 1
    if not updated:
        raise RuntimeError("No TechScope navigation entry was installed")
    home = site/"index.html"
    h = read(home)
    if 'id="connectivity-spotlight"' not in h:
        anchor = '<div class="hero-actions">'
        if anchor not in h:
            raise RuntimeError("Missing home navigation anchor")
        h = h.replace(anchor, anchor+'<a id="connectivity-spotlight" class="button" href="'+BASE+ROUTE+'">Explorar conectividad y 5G →</a>',1)
        write(home,h)
    for route in ("telecomunicaciones", "datos", "territorio"):
        p = site/route/"index.html"
        if not p.is_file():
            continue
        h = read(p)
        if 'id="connectivity-module-link"' not in h:
            m = re.search(r'<main\b[^>]*>',h)
            if m:
                block = '<section id="connectivity-module-link" class="wrap"><p><a class="button" href="'+BASE+ROUTE+'">Explorar conectividad, 5G y brechas comunales →</a></p></section>'
                write(p,h[:m.end()]+block+h[m.end():])
    # The runtime home renderer replaces hero-actions; retain the native CTA.
    nav_script=site/"assets/navigation.js"
    nav_js=read(nav_script)
    old="""if(actions)actions.innerHTML='<a class="button" href="radar/">Explorar el radar &rarr;</a>';"""
    new="""if(actions)actions.innerHTML='<a class="button" href="radar/">Explorar el radar &rarr;</a><a id="connectivity-spotlight" class="button" href="conectividad/">Explorar conectividad y 5G &rarr;</a>';"""
    if old in nav_js:
        write(nav_script,nav_js.replace(old,new,1))
    elif new not in nav_js:
        raise RuntimeError("Home runtime navigation changed; verify connectivity CTA")
    # Ensure the new runtime asset is fetched rather than a cached version.
    h=read(home)
    h=re.sub(r'(assets/navigation\.js\?v=)[^"]+',r'\g<1>20261203-connectivity',h)
    write(home,h)
    sitemap=site/"sitemap.xml"
    ns="http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("",ns)
    tree=ET.parse(sitemap)
    root=tree.getroot()
    if BASE+ROUTE not in {n.text for n in root.findall(f".//{{{ns}}}loc")}:
        ET.SubElement(ET.SubElement(root,f"{{{ns}}}url"),f"{{{ns}}}loc").text=BASE+ROUTE
        tree.write(sitemap,encoding="utf-8",xml_declaration=True)
    print(f"Connectivity native route built: {dest}; navigation links: {updated}")
    print("Upstream:",subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"],text=True).strip())

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,default=Path("site"))
    p.add_argument("--source",type=Path,required=True)
    args=p.parse_args()
    build(args.site,args.source)
