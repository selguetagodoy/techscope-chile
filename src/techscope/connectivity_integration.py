"""Publish the existing connectivity dashboard as a native TechScope route."""
from pathlib import Path
import argparse
import csv
import json
import hashlib
import gzip
import math
import statistics
from html import escape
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
    "data/metadata/communal_master_dictionary.csv",
    "data/subtel_sector_series/source_manifest_2026_09.csv",
    "data/ookla/territorial/chile_2026q3_regions.csv",
    "data/ookla/territorial/chile_2026q2_communes.csv",
    "data/ookla/territorial/chile_2026q1_communes.csv",
    "data/subtel_sector_series/mobile_connections_by_technology_monthly.csv",
    "data/subtel_sector_series/fixed_connections_monthly.csv",
)
def read(p):
    return p.read_text(encoding="utf-8")

def write(p, text):
    p.write_text(text, encoding="utf-8")


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise RuntimeError(f"Empty connectivity dataset: {path}")
    return rows

def validate_data(source):
    for name in FILES:
        if name.endswith(".csv"):
            csv_rows(source/name)
    master = csv_rows(source/FILES[4])
    codes = [int(row["comuna"]) for row in master]
    geo = json.loads(read(source/"geo/chile_communes.geojson"))
    features = [int(f["properties"]["commune_code"]) for f in geo["features"]]
    if len(codes) != 346 or len(set(codes)) != len(codes):
        raise RuntimeError("Expected 346 unique statistical communes")
    if len(features) != 345 or len(set(features)) != len(features) or set(codes)-set(features) != {12202} or set(features)-set(codes):
        raise RuntimeError("Unexpected cartographic universe; verify territorial codes")
    snapshot = csv_rows(source/"data/subtel_sector_2026/sector_snapshot_2026q3.csv")
    periods = sorted({row["period"] for row in snapshot})
    latest = periods[-1]
    current = [row for row in snapshot if row["period"] == latest]
    if len({row["indicator"] for row in current}) != len(current):
        raise RuntimeError("Duplicated sector indicators")
    values = {row["indicator"]: float(row["value"]) for row in current if row["value"].strip()}
    total = values["mobile_internet_all_technologies"]
    if total <= 0 or sum(values[f"accesses_{n}g"] for n in range(2,6)) != total:
        raise RuntimeError("Mobile technology totals do not reconcile")
    if values["fiber_connections"] > values["fixed_internet_accesses"] or values["fixed_internet_accesses"] <= 0:
        raise RuntimeError("Invalid fixed access denominator")
    adoption = csv_rows(source/"data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv")
    last = max(adoption, key=lambda row: row["period"])
    if last["period"] != latest or any(float(last[f"connections_{n}g"]) != values[f"accesses_{n}g"] for n in (4,5)):
        raise RuntimeError("Adoption series and snapshot do not reconcile")
    quality = csv_rows(source/"data/ookla/chile_2024q1_2026q3_longitudinal.csv")
    mobile = sorted((row for row in quality if row["network"] == "mobile"), key=lambda row: (int(row["year"]), int(row["quarter"])))
    if not mobile or any(float(row["tests"]) <= 0 for row in mobile):
        raise RuntimeError("Invalid mobile measurements")
    if len({row["period"] for row in mobile}) != len(mobile):
        raise RuntimeError("Duplicate Ookla mobile period")
    return latest, values, mobile[-1]

def fmt(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", "@").replace(".", ",").replace("@", ".")

def editorial_html(period, v, q):
    gap = v["accesses_5g"] - v["accesses_4g"]
    relation = "supera" if gap > 0 else "queda por debajo de" if gap < 0 else "iguala"
    adoption = f"En {period}, el 5G {relation} al 4G" + (f" por {fmt(abs(gap))} conexiones" if gap else "") + f". Participación del 5G: {fmt(100*v['accesses_5g']/v['mobile_internet_all_technologies'],1)} % del total 2G–5G. Son conexiones, no personas únicas."
    quality = f"En {q['period']}, la descarga móvil observada fue de {fmt(float(q['download_mbps_test_weighted']),2)} Mbps, sobre {fmt(float(q['tests']))} tests. La media pondera tiles por tests y no representa exclusivamente 5G ni a toda la población."
    urban = v["fixed_household_penetration_urban"]
    rural = v["fixed_household_penetration_rural"]
    social = f"En {period}, SUBTEL estima {fmt(urban,1)} % urbano y {fmt(rural,1)} % rural de penetración fija: diferencia de {fmt(urban-rural,1)} puntos porcentuales. No equivale a hogares únicos observados."
    cards = [("Adopción tecnológica",adoption,"data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv","Serie SUBTEL"),("Desempeño observado",quality,"data/ookla/chile_2024q1_2026q3_longitudinal.csv","Serie Ookla"),("Brecha urbano-rural",social,"data/subtel_sector_2026/sector_snapshot_2026q3.csv","Datos SUBTEL")]
    return '<section class="insight-strip" aria-label="Hallazgos del último corte">' + "".join(f'<article><h3>{escape(title)}</h3><p>{escape(body)} <a href="{url}" download>{label}</a>.</p></article>' for title,body,url,label in cards) + '</section>'

def open_data_html():
    downloads = [("Maestro comunal integrado",FILES[4]),("Maestro comunal base",FILES[5]),("Cartografía GeoJSON",FILES[3]),("Indicadores sectoriales SUBTEL",FILES[6]),("Serie mensual 4G y 5G",FILES[10]),("Serie trimestral nacional Ookla",FILES[11]),("Datos comunales Ookla Q3 2026",FILES[12]),("Uso de Internet por edad",FILES[7]),("Economía de operadores",FILES[8]),("Diccionario de variables",FILES[13]),("Manifiesto de fuentes SUBTEL",FILES[14]),("Datos regionales Ookla Q3 2026",FILES[15]),("Datos comunales Ookla Q2 2026",FILES[16]),("Datos comunales Ookla Q1 2026",FILES[17]),("Serie móvil por tecnología",FILES[18]),("Serie histórica fija",FILES[19])]
    return '<section id="datos-abiertos" class="panel detail" aria-labelledby="open-data-title"><h2 id="open-data-title">Centro de datos abiertos</h2><p>Descargas del corte publicado. Las unidades y universos se documentan en los archivos y en el repositorio científico; consultar licencias y términos de las fuentes originales antes de reutilizar.</p><ul>' + "".join(f'<li><a href="{url}" download>{escape(label)}</a></li>' for label,url in downloads) + '</ul><p><a href="manifest.json">Manifiesto de procedencia, versión y SHA-256</a> · <a href="https://github.com/selguetagodoy/Chile-Digital-Inclusion">Metodología, scripts y versiones científicas</a></p></section>'


def numeric(row, key):
    try:
        value = float(row.get(key, ""))
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None

def avg_ranks(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    result = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        for k in order[i:j]:
            result[k] = (i + 1 + j) / 2
        i = j
    return result

def spearman(points):
    if len(points) < 3:
        return None
    try:
        return statistics.correlation(avg_ranks([p[1] for p in points]), avg_ranks([p[2] for p in points]))
    except statistics.StatisticsError:
        return None

def scatter_svg(points, ylabel, yunit, y_max):
    w, h, left, top, right, bottom = 640, 300, 64, 20, 18, 50
    pw, ph = w-left-right, h-top-bottom
    sx = lambda x: left + pw*x/100
    sy = lambda y: top + ph*(1-y/y_max)
    xm, ym = statistics.median(p[1] for p in points), statistics.median(p[2] for p in points)
    grid = []
    for i in range(6):
        x, y = i*20, i*y_max/5
        grid.append(f'<line x1="{sx(x):.2f}" x2="{sx(x):.2f}" y1="{top}" y2="{top+ph}" stroke="#e5eaf0"/><text x="{sx(x):.2f}" y="{top+ph+19}" text-anchor="middle">{x}</text>')
        grid.append(f'<line x1="{left}" x2="{left+pw}" y1="{sy(y):.2f}" y2="{sy(y):.2f}" stroke="#e5eaf0"/><text x="{left-9}" y="{sy(y)+4:.2f}" text-anchor="end">{fmt(y,0)}</text>')
    dots = []
    for row,x,y in points:
        name = row["comuna_nombre"]
        dots.append(f'<circle cx="{sx(x):.2f}" cy="{sy(y):.2f}" r="3.2" fill="#187c83" fill-opacity=".55"><title>{escape(name)}: {fmt(x,1)} % rural; {fmt(y,1)} {escape(yunit)}</title></circle>')
    median_lines = f'<path d="M {sx(xm):.2f} {top} V {top+ph} M {left} {sy(ym):.2f} H {left+pw}" stroke="#53677c" stroke-width="1.5" stroke-dasharray="5 4" fill="none"/>'
    label = f'{ylabel} frente a ruralidad de hogares, {len(points)} comunas. Medianas: {fmt(xm,1)} por ciento rural y {fmt(ym,1)} {yunit}.'
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label,quote=True)}" style="display:block;width:100%;height:auto;font-size:12px;fill:#43566b">{"".join(grid)}{median_lines}{"".join(dots)}<text x="{left+pw/2}" y="{h-8}" text-anchor="middle">Hogares rurales (%)</text><text x="12" y="{top+ph/2}" text-anchor="middle" transform="rotate(-90 12 {top+ph/2})">{escape(ylabel)} ({escape(yunit)})</text></svg>'

def territorial_intelligence(source, dest):
    rows = csv_rows(source/FILES[4])
    # Discover only quarters with corresponding measured-value and sample-size columns.
    columns = set(rows[0])
    quarters = sorted(m.group(1) for key in columns if (m := re.fullmatch(r"ookla_mobile_download_mbps_(\d{4}q[1-4])", key)) and f"ookla_mobile_tests_{m.group(1)}" in columns)
    if not quarters:
        raise RuntimeError("No complete Ookla commune fields")
    latest = quarters[-1]
    previous = quarters[-2] if len(quarters)>1 else None
    def valid_pct(v):
        return v is not None and 0 <= v <= 100
    def points_for(key, measured=False):
        pts=[]
        for row in rows:
            x,y=numeric(row,"hogares_rurales_pct"),numeric(row,key)
            if not valid_pct(x) or y is None or y<0 or (not measured and not valid_pct(y)):
                continue
            if measured and (numeric(row,f"ookla_mobile_tests_{latest}") or 0)<100:
                continue
            pts.append((row,x,y))
        return pts
    access=points_for("hogares_sin_internet_pct")
    speed=points_for(f"ookla_mobile_download_mbps_{latest}",True)
    def card(points,title,unit,note,maximum):
        if not points:
            return f'<article class="panel"><h3>{escape(title)}</h3><p>Sin datos comparables.</p></article>'
        rho=spearman(points)
        stat="N/D" if rho is None else fmt(rho,2)
        xm,ym=statistics.median(p[1] for p in points),statistics.median(p[2] for p in points)
        return f'<article class="panel trend-panel"><div class="panel-header"><h3>{escape(title)}</h3><p>{len(points)} comunas · Spearman ρ = {stat}</p></div><div class="trend-chart">{scatter_svg(points,title,unit,maximum)}</div><p class="trend-note">Medianas: ruralidad {fmt(xm,1)} %; {fmt(ym,1)} {escape(unit)}. {escape(note)}</p></article>'
    charts=card(access,"Hogares sin Internet","%","Censo/Atlas 2024. Asociación ecológica descriptiva, no causal; cada comuna pesa igual.",max(10,math.ceil(max((p[2] for p in access),default=0)/10)*10))
    charts+=card(speed,"Descarga móvil observada","Mbps",f"Ookla {latest.upper()}; mínimo 100 tests por comuna. No representa toda la población.",max(25,math.ceil(max((p[2] for p in speed),default=0)/25)*25))
    changes=[]
    if previous:
        for row in rows:
            a,b=numeric(row,f"ookla_mobile_download_mbps_{previous}"),numeric(row,f"ookla_mobile_download_mbps_{latest}")
            ta,tb=numeric(row,f"ookla_mobile_tests_{previous}"),numeric(row,f"ookla_mobile_tests_{latest}")
            if a is not None and a>0 and b is not None and b>=0 and ta is not None and ta>=100 and tb is not None and tb>=100:
                changes.append({"comuna":str(row["comuna"]).zfill(5),"nombre":row["comuna_nombre"],"region":row["region_nombre"],"periodo_anterior":previous,"periodo_actual":latest,"mbps_anterior":a,"mbps_actual":b,"tests_anterior":ta,"tests_actual":tb,"variacion_mbps":round(b-a,3),"variacion_pct":round(100*(b-a)/a,3)})
    output=dest/"data/territorial-insights.csv"
    keys=["comuna","nombre","region","periodo_anterior","periodo_actual","mbps_anterior","mbps_actual","tests_anterior","tests_actual","variacion_mbps","variacion_pct"]
    with output.open("w",encoding="utf-8-sig",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=keys);writer.writeheader();writer.writerows(sorted(changes,key=lambda x:x["variacion_mbps"],reverse=True))
    change_html=""
    if changes:
        up=sum(r["variacion_mbps"]>0 for r in changes);down=sum(r["variacion_mbps"]<0 for r in changes)
        med=statistics.median(r["variacion_mbps"] for r in changes)
        ordered=sorted(changes,key=lambda r:r["variacion_mbps"])
        examples=ordered[-3:][::-1]+ordered[:3]
        trs="".join(f'<tr><td>{escape(r["nombre"])}</td><td>{fmt(r["mbps_anterior"],1)}</td><td>{fmt(r["mbps_actual"],1)}</td><td>{fmt(r["variacion_mbps"],1)}</td><td>{fmt(r["tests_anterior"])} / {fmt(r["tests_actual"])}</td></tr>' for r in examples)
        change_html=f'<h3>Variación de desempeño observado: {previous.upper()} → {latest.upper()}</h3><p>{len(changes)} comunas con al menos 100 tests en ambos trimestres; {up} aumentaron, {down} disminuyeron y {len(changes)-up-down} no cambiaron a la precisión disponible. Mediana de cambios: {fmt(med,1)} Mbps. Variaciones observadas, no mejoras o deterioros causales de la red; cambia la composición de tests.</p><div class="finance-scroll"><table><caption>Mayores aumentos y disminuciones en Mbps; tests por trimestre</caption><thead><tr><th scope="col">Comuna</th><th scope="col">Anterior</th><th scope="col">Actual</th><th scope="col">Δ Mbps</th><th scope="col">Tests</th></tr></thead><tbody>{trs}</tbody></table></div><p><a href="data/territorial-insights.csv" download>Descargar todas las variaciones comparables y sus tests (CSV)</a></p>'
    html=f'<section id="inteligencia-territorial" class="panel detail" aria-labelledby="territorial-intel-title"><h2 id="territorial-intel-title">Inteligencia territorial y brechas digitales</h2><p>Relaciones entre ruralidad, acceso y desempeño observado. Las medianas dividen el universo de cada gráfico; no son umbrales normativos.</p><div class="trend-grid">{charts}</div>{change_html}<p class="footer-note">Fuentes: <a href="{FILES[4]}">maestro comunal integrado</a> · <a href="{FILES[13]}">diccionario de variables</a> · Censo/Atlas y Ookla Open Data. No se utiliza una variable de pobreza ni población que no esté validada en el maestro.</p></section>'
    return html, {"latest_quarter":latest,"previous_quarter":previous,"minimum_tests":100,"access_communes":len(access),"mobile_communes":len(speed),"paired_communes":len(changes),"access_spearman":spearman(access),"mobile_spearman":spearman(speed)}

def build(site, source):
    required = ("index.html",) + FILES
    missing = [p for p in required if not (source/p).is_file()]
    if missing:
        raise RuntimeError("Missing upstream connectivity files: " + ", ".join(missing))
    period, values, latest_quality = validate_data(source)
    dest = site/ROUTE
    dest.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = dest/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source/name, target)
    # Preserve the original scientific geometry and offer a byte-identical compressed transport.
    geometry = dest/"geo/chile_communes.geojson"
    raw_geo = geometry.read_bytes()
    packed_geo = gzip.compress(raw_geo, compresslevel=6, mtime=0)
    if gzip.decompress(packed_geo) != raw_geo:
        raise RuntimeError("Lossless geometry compression check failed")
    geometry.with_suffix(".geojson.gz").write_bytes(packed_geo)
    print(f"GeoJSON transport: {len(raw_geo)} -> {len(packed_geo)} bytes")
    html = read(source/"index.html")
    html = html.replace("</head>", '<meta name="techscope-geo-gzip" content="true"></head>', 1)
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
    html, count = re.subn(r'<section class="insight-strip"[^>]*>[\s\S]*?</section>', lambda _: editorial_html(period, values, latest_quality), html, count=1)
    if count != 1:
        raise RuntimeError("Missing dashboard insight section")
    intelligence, intelligence_meta = territorial_intelligence(source, dest)
    html = html.replace("</main>", intelligence+open_data_html()+"</main>", 1)
    html = html.replace('<nav class="dashboard-nav" aria-label="Secciones del observatorio">', '<nav class="dashboard-nav" aria-label="Secciones del observatorio"><a href="#inteligencia-territorial">Brechas territoriales</a>', 1)
    html = html.replace('<nav class="dashboard-nav" aria-label="Secciones del observatorio">', '<nav class="dashboard-nav" aria-label="Secciones del observatorio"><a href="#datos-abiertos">Datos abiertos</a>', 1)
    revision = subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"],text=True).strip()
    manifest = {"source_repository":"https://github.com/selguetagodoy/Chile-Digital-Inclusion","source_commit":revision,"subtel_period":period,"ookla_period":latest_quality["period"],"statistical_communes":346,"cartographic_communes":345,"files":[{"path":name,"bytes":(dest/name).stat().st_size,"sha256":hashlib.sha256((dest/name).read_bytes()).hexdigest()} for name in FILES if name.startswith(("data/","geo/"))]}
    derived = dest/"data/territorial-insights.csv"
    manifest["territorial_intelligence"] = intelligence_meta
    manifest["files"].append({"path":"data/territorial-insights.csv","bytes":derived.stat().st_size,"sha256":hashlib.sha256(derived.read_bytes()).hexdigest()})
    manifest["geometry_transport"] = {"path":"geo/chile_communes.geojson.gz","bytes":len(packed_geo),"sha256":hashlib.sha256(packed_geo).hexdigest(),"original_bytes":len(raw_geo),"lossless":True}
    write(dest/"manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    # Version static assets by their actual content, not by a fixed date.
    for name in FILES[:3]:
        version = hashlib.sha256((dest/name).read_bytes()).hexdigest()[:12]
        html = re.sub(re.escape(name)+r'(?:\?v=[^"\s]+)?', name+"?v="+version, html)
    graph = {"@context":"https://schema.org","@graph":[{"@type":"Dataset","@id":BASE+ROUTE+"#communal-dataset","name":"Conectividad e inclusión digital comunal de Chile","description":"Maestro estadístico de 346 comunas que distingue conexiones, infraestructura registrada, condiciones de hogares y desempeño observado.","url":BASE+ROUTE,"creator":{"@id":"https://selguetagodoy.github.io/#person"},"spatialCoverage":{"@type":"Place","name":"Chile"},"distribution":{"@type":"DataDownload","contentUrl":BASE+ROUTE+FILES[4],"encodingFormat":"text/csv"}},{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"TechScope Chile","item":BASE},{"@type":"ListItem","position":2,"name":"Conectividad","item":BASE+ROUTE}]}]}
    html = html.replace("</head>", '<script id="connectivity-discovery" type="application/ld+json">'+json.dumps(graph,ensure_ascii=True)+"</script></head>",1)
    write(dest/"index.html", html)
    search = site/"data/search-index.json"
    if search.is_file():
        index = json.loads(read(search))
        item = {"id":"techscope-connectivity-observatory","title":"Conectividad, infraestructura digital y 5G en Chile","summary":"Observatorio comunal de conectividad: 346 comunas, brecha digital, acceso fijo y móvil, infraestructura, SUBTEL y Ookla Open Data; datos abiertos y comparador territorial.","organization":"TechScope Chile","published_at":"","document_date":"","source_id":"techscope","record_type":"dataset","bulletin":"","tags":["telecomunicaciones","5G","conectividad","datos abiertos"],"url":BASE+ROUTE,"detail_url":ROUTE}
        index["items"] = [row for row in index["items"] if row.get("id") != item["id"]]+[item]
        write(search,json.dumps(index,ensure_ascii=False,separators=(",",":")))
    css = dest/"assets/dashboard.css"
    write(css, read(css)+'''
.ts-native-header{display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;padding:14px clamp(16px,4vw,56px);border-bottom:1px solid #dfe3e8;background:#fff}.ts-native-brand{display:flex;align-items:center;gap:12px;color:#17354a;text-decoration:none}.ts-native-brand strong,.ts-native-brand small{display:block}.ts-native-brand small{font-size:10px;letter-spacing:.06em;color:#526b79}.ts-native-header nav{display:flex;flex-wrap:wrap;gap:16px}.ts-native-header nav a{font-size:13px;font-weight:650;color:#17354a;text-decoration:none}.ts-native-header nav a[aria-current]{text-decoration:underline;text-underline-offset:5px}.ts-native-header a:focus-visible{outline:3px solid #187c83;outline-offset:3px}@media(max-width:620px){.ts-native-header nav{gap:12px}}
''')
    # Hash the final branded stylesheet, including the TechScope-specific CSS.
    css_version = hashlib.sha256(css.read_bytes()).hexdigest()[:12]
    final_html = read(dest/"index.html")
    final_html = re.sub(r'(assets/dashboard\.css\?v=)[0-9a-f]+', lambda match: match.group(1)+css_version, final_html)
    write(dest/"index.html", final_html)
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
    if not updated and link not in read(site/"index.html"):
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
