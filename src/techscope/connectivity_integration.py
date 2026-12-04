"""Publish the Chile Digital Inclusion connectivity dashboard as a native TechScope route.

Runs at every Pages deployment (see .github/workflows/deploy-pages.yml):

1. validates the upstream data contract (schema, 346 communes, unique codes,
   geometry ↔ master correspondence, non-empty series). Any failure aborts the
   build, so GitHub Pages keeps serving the last valid deployment;
2. copies the dashboard and its data into ``site/conectividad/``;
3. regenerates the verifiable findings (connectivity_insights) and writes them
   as static, indexable HTML plus JSON/CSV;
4. pre-renders headline figures so the page is informative without JavaScript;
5. adds Dataset structured data, a SHA-256 manifest, navigation entry points
   across TechScope and an internal-search record.

The upstream repository remains the scientific source of truth (DOI, versions);
this step never writes back to it.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

from techscope.connectivity_insights import build as build_insights
from techscope.connectivity_insights import fmt, month_label, quarter_label, render_html, write_outputs

BASE = "https://selguetagodoy.github.io/techscope-chile/"
ROUTE = "conectividad/"
UPSTREAM = "https://github.com/selguetagodoy/Chile-Digital-Inclusion"
DOI = "https://doi.org/10.5281/zenodo.22921190"
MASTER = "data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv"
REQUIRED = (
    "assets/dashboard.js", "assets/dashboard.css", "assets/connectivity-trends.js",
    "geo/chile_communes.geojson",
    MASTER,
    "data/communal_master/chile_digital_inclusion_communes_2026.csv",
    "data/subtel_sector_2026/sector_snapshot_2026q3.csv",
    "data/subtel_longitudinal/subtel_internet_use_by_age_2025.csv",
    "data/economics/telecom_financials_2024_2026.csv",
    "data/economics/README.md",
    "data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv",
    "data/ookla/chile_2024q1_2026q3_longitudinal.csv",
    "data/ookla/territorial/chile_2026q3_communes.csv",
)
OPTIONAL = (
    "geo/chile_communes_web.geojson",
    "geo/geometry_coverage.csv",
    "data/subtel_sector_series/mobile_connections_by_technology_monthly.csv",
    "data/subtel_sector_series/source_manifest_2026_09.csv",
    "data/ookla/territorial/chile_2026q3_regions.csv",
    "data/metadata/communal_master_dictionary.csv",
)
FILES = REQUIRED + OPTIONAL  # kept for backwards compatibility
MASTER_COLUMNS = {
    "comuna", "comuna_nombre", "region", "region_nombre", "hogares_total", "hogares_validos_internet",
    "hogares_sin_internet_n", "hogares_sin_internet_pct", "hogares_con_internet_fija_pct",
    "mobile_5g_point_records_2025m03", "ookla_mobile_download_mbps_2026q3", "ookla_mobile_tests_2026q3",
}


class ContractError(RuntimeError):
    """Upstream data does not satisfy the publication contract."""


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def write(p: Path, text: str) -> None:
    p.write_text(text, encoding="utf-8")


def csv_rows(p: Path) -> list[dict]:
    with p.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def validate(source: Path) -> dict:
    """Fail loudly instead of publishing an empty or inconsistent dataset."""
    missing = [p for p in ("index.html",) + REQUIRED if not (source / p).is_file()]
    if missing:
        raise ContractError("Missing upstream connectivity files: " + ", ".join(missing))
    rows = csv_rows(source / MASTER)
    lacking = MASTER_COLUMNS - set(rows[0]) if rows else MASTER_COLUMNS
    if lacking:
        raise ContractError(f"Master lacks columns: {sorted(lacking)}")
    codes = [int(float(r["comuna"])) for r in rows]
    if len(codes) != 346 or len(set(codes)) != 346:
        raise ContractError(f"Master must have 346 unique communes; got {len(codes)} rows / {len(set(codes))} unique")
    geo_name = "geo/chile_communes_web.geojson" if (source / "geo/chile_communes_web.geojson").is_file() else "geo/chile_communes.geojson"
    geo = json.loads(read(source / geo_name))
    geo_codes = {int(f["properties"]["commune_code"]) for f in geo["features"]}
    if len(geo_codes) < 345 or not geo_codes <= set(codes):
        raise ContractError(f"{geo_name}: {len(geo_codes)} polygons; codes outside master: {sorted(geo_codes - set(codes))[:5]}")
    for series in ("data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv", "data/ookla/chile_2024q1_2026q3_longitudinal.csv"):
        if len(csv_rows(source / series)) < 4:
            raise ContractError(f"Series too short: {series}")
    return {"communes": len(codes), "polygons": len(geo_codes), "geometry_file": geo_name,
            "communes_without_polygon": sorted(set(codes) - geo_codes)}


def prerender_figures(html: str, source: Path) -> str:
    """Fill headline KPIs server-side; the client script refreshes them."""
    snap = {r["indicator"]: r for r in csv_rows(source / "data/subtel_sector_2026/sector_snapshot_2026q3.csv")}
    conv = csv_rows(source / "data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv")[-1]
    mob = [r for r in csv_rows(source / "data/ookla/chile_2024q1_2026q3_longitudinal.csv") if r["network"] == "mobile"][-1]
    sign = lambda x: ("+" if x > 0 else "−" if x < 0 else "") + fmt(abs(x))
    values = {
        "lead-5g": fmt(float(conv["connections_5g"]) / 1e6, 2) + " M",
        "lead-5g-note": f"{sign(float(snap['accesses_5g_yoy_growth']['value']))}% interanual · SUBTEL · {month_label(conv['period'])}",
        "lead-share": fmt(100 * float(snap["accesses_5g"]["value"]) / float(snap["mobile_internet_all_technologies"]["value"])) + "%",
        "lead-speed": fmt(float(mob["download_mbps_test_weighted"])) + " Mbps",
        "lead-speed-note": f"{sign(float(mob['download_qoq_pct']))}% vs trimestre anterior · Ookla · {quarter_label(mob['period'])}",
        "lead-latency": fmt(float(mob["latency_ms_test_weighted"])) + " ms",
        "lead-latency-note": f"{sign(float(mob['latency_qoq_pct']))}% vs trimestre anterior · Ookla · {quarter_label(mob['period'])}",
    }
    for el_id, text in values.items():
        html = re.sub(r'(<div class="(?:value|note)" id="' + re.escape(el_id) + r'"[^>]*>)[^<]*(</div>)', lambda m: m.group(1) + escape(text) + m.group(2), html, count=1)
    return html


def dataset_jsonld(source: Path, published: list[str], build_date: str) -> str:
    conv = csv_rows(source / "data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv")
    person = {"@type": "Person", "@id": "https://selguetagodoy.github.io/#person", "name": "Sebastián Elgueta Godoy", "url": "https://selguetagodoy.github.io/"}
    dist = []
    for rel in published:
        if rel.endswith((".csv", ".geojson", ".json")):
            enc = "text/csv" if rel.endswith(".csv") else "application/geo+json" if rel.endswith(".geojson") else "application/json"
            dist.append({"@type": "DataDownload", "encodingFormat": enc, "contentUrl": BASE + ROUTE + rel, "name": rel.rsplit("/", 1)[-1]})
    dataset = {
        "@context": "https://schema.org", "@type": "Dataset", "@id": BASE + ROUTE + "#dataset",
        "name": "Conectividad e infraestructura digital de Chile por comuna (TechScope Chile · Chile Digital Inclusion)",
        "alternateName": ["Chile connectivity and digital infrastructure dataset", "Brecha digital comunal Chile"],
        "description": ("Base comunal integrada de 346 comunas con acceso a Internet y equipamiento de hogares (Censo 2024), registros públicos de red 4G/5G y "
                        "conexiones fijas (SUBTEL), conectividad educativa (Mineduc) y desempeño observado de red (Ookla Open Data), junto con series nacionales "
                        "mensuales de conexiones móviles por tecnología y trimestrales de calidad de red."),
        "url": BASE + ROUTE, "sameAs": [UPSTREAM, DOI], "identifier": DOI, "inLanguage": "es-CL",
        "keywords": ["5G Chile", "brecha digital", "conectividad móvil", "SUBTEL", "Ookla", "Censo 2024", "comunas de Chile", "digital inclusion Chile", "Chile telecommunications statistics"],
        "creator": person, "publisher": person, "isAccessibleForFree": True,
        "temporalCoverage": f"{conv[0]['period']}/{conv[-1]['period']}", "dateModified": build_date,
        "spatialCoverage": {"@type": "Place", "name": "Chile", "geo": {"@type": "GeoShape", "box": "-56.0 -109.5 -17.4 -66.4"}},
        "variableMeasured": ["Hogares sin Internet (%)", "Hogares con Internet fija (%)", "Hogares con computador (%)", "Registros de red 4G/5G", "Conexiones fijas residenciales por 100 hogares", "Velocidad de descarga y subida (Mbps)", "Latencia (ms)", "Conexiones móviles por tecnología"],
        "measurementTechnique": "Agregación comunal de fuentes públicas; desempeño Ookla ponderado por tests y asignado por centroide de tile.",
        "usageInfo": UPSTREAM + "/blob/main/NOTICE.md",
        "citation": DOI,
        "isPartOf": {"@type": "DataCatalog", "name": "TechScope Chile · catálogo de datos", "url": BASE + "datasets/"},
        "distribution": dist,
    }
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "TechScope Chile", "item": BASE},
        {"@type": "ListItem", "position": 2, "name": "Estadísticas y Atlas", "item": BASE + "datos/"},
        {"@type": "ListItem", "position": 3, "name": "Conectividad e infraestructura digital", "item": BASE + ROUTE}]}
    payload = json.dumps([dataset, crumbs], ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return '<script id="connectivity-dataset" type="application/ld+json">' + payload + "</script>"


def search_record(site: Path, build_date: str) -> None:
    path = site / "data/search-index.json"
    if not path.is_file():
        return
    data = json.loads(read(path))
    items = data["items"] if isinstance(data, dict) else data
    rid = "techscope-modulo:conectividad"
    items[:] = [i for i in items if i.get("id") != rid]
    items.insert(0, {
        "id": rid, "title": "Conectividad e infraestructura digital: 5G, velocidad móvil y brecha digital por comuna",
        "summary": "Observatorio de conectividad de TechScope Chile: adopción 4G/5G (SUBTEL), calidad de red observada (Ookla), mapa y ranking de 346 comunas, comparador territorial y datos abiertos.",
        "organization": "TechScope Chile", "published_at": build_date + "T00:00:00Z", "source_id": "techscope", "record_type": "estadistica",
        "tags": ["conectividad", "5G", "4G", "brecha digital", "SUBTEL", "Ookla", "comunas", "telecomunicaciones"],
        "url": BASE + ROUTE, "detail_url": BASE + ROUTE,
    })
    write(path, json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def build(site: Path, source: Path) -> None:
    contract = validate(source)
    build_date = dt.date.today().isoformat()
    upstream_sha = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    dest = site / ROUTE
    dest.mkdir(parents=True, exist_ok=True)
    published = []
    for name in FILES:
        if not (source / name).is_file():
            print("Optional upstream file absent:", name)
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
        published.append(name)

    insights = build_insights(source)
    write_outputs(insights, dest / "data/insights")
    published += ["data/insights/connectivity_insights.json", "data/insights/connectivity_insights.csv"]

    html = read(source / "index.html")
    # Ensure the Leaflet CSS is accepted; the map must not expand to tile dimensions.
    html = html.replace("sha256-p4NxAoJBhIINfQ3ynxNVZB9cfE0q4Jm9MZQnMDJ7G3s=", "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=")
    if "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" not in html:
        raise ContractError("Unexpected Leaflet stylesheet integrity")
    html = html.replace('<html lang="es">', '<html lang="es-CL">')
    html = re.sub(r"<title>.*?</title>", "<title>Conectividad e infraestructura digital en Chile: 5G, velocidad móvil y brecha comunal | TechScope Chile</title>", html, count=1)
    desc = (f"Datos abiertos de conectividad en Chile: {fmt(insights[0].values.get('connections_5g', 0) / 1e6, 2)} millones de conexiones 5G (SUBTEL), "
            "velocidad móvil observada (Ookla), mapa y ranking de 346 comunas, comparador territorial y descargas CSV. Por Sebastián Elgueta Godoy.")
    html = re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="' + escape(desc, quote=True) + '">', html, count=1)
    html = re.sub(r'<link[^>]+rel="canonical"[^>]*>', "", html)
    head_extra = ('<link rel="canonical" href="' + BASE + ROUTE + '">\n'
                  '<meta property="og:url" content="' + BASE + ROUTE + '">\n'
                  '<meta property="og:image" content="' + BASE + 'assets/og-share.png">\n'
                  '<meta name="twitter:card" content="summary_large_image">\n'
                  '<meta name="author" content="Sebastián Elgueta Godoy">\n'
                  '<link rel="alternate" type="application/json" href="' + BASE + ROUTE + 'data/insights/connectivity_insights.json" title="Hallazgos verificables">\n'
                  + dataset_jsonld(source, published, build_date) + "\n")
    html = html.replace("</head>", head_extra + "</head>", 1)
    # Legacy-visualizer notices only make sense on the old URL.
    html = re.sub(r"<aside[^>]*data-legacy-only[^>]*>[\s\S]*?</aside>", "", html)
    brand = ('<header class="ts-native-header"><a class="ts-native-brand" href="' + BASE + '"><img src="' + BASE + 'assets/brand.svg" width="38" height="38" alt=""><span><strong>TECHSCOPE CHILE</strong><small>INTELIGENCIA REGULATORIA DIGITAL</small></span></a>'
             '<nav aria-label="Navegación TechScope"><a href="' + BASE + '">Inicio</a><a href="' + BASE + 'telecomunicaciones/">Telecomunicaciones</a><a href="' + BASE + 'datos/">Estadísticas y Atlas</a><a href="' + BASE + 'territorio/">Fichas territoriales</a><a href="' + BASE + ROUTE + '" aria-current="page">Conectividad</a></nav></header>'
             '<nav class="ts-breadcrumb" aria-label="Ruta"><a href="' + BASE + '">TechScope Chile</a> / <a href="' + BASE + 'datos/">Estadísticas y Atlas</a> / <span>Conectividad e infraestructura digital</span></nav>')
    html = html.replace("<body>", "<body>\n" + brand, 1)
    html = re.sub(r'<a class="platform-back"[^>]*>.*?</a>', "", html, count=1)
    # Static, indexable findings (replace both the current container and the legacy strip).
    static = render_html(insights)
    if 'id="insight-grid"' in html:
        html = re.sub(r'<div class="insight-grid" id="insight-grid">[\s\S]*?</article></div>', lambda _: static, html, count=1)
    elif 'class="insight-strip"' in html:
        html = re.sub(r'<section class="insight-strip"[\s\S]*?</section>', lambda _: '<section id="hallazgos" class="insights"><h2>Hallazgos verificables</h2>' + static + "</section>", html, count=1)
    else:
        raise ContractError("Upstream index has no findings container")
    html = prerender_figures(html, source)
    footer = ('<footer class="footer-note ts-method"><p><strong>Cómo leer estos datos.</strong> Conexiones no son personas; registros de red no son torres únicas ni cobertura; '
              'Ookla mide desempeño observado en pruebas voluntarias, no calidad universal del servicio; las tasas censales y las estimaciones sectoriales de SUBTEL usan universos distintos. '
              f'Corte publicado: {escape(month_label(csv_rows(source / "data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv")[-1]["period"]))} (SUBTEL) · '
              f'{escape(quarter_label([r for r in csv_rows(source / "data/ookla/chile_2024q1_2026q3_longitudinal.csv")][-1]["period"]))} (Ookla) · Censo 2024. '
              f'Actualizado el {build_date} desde <a href="{UPSTREAM}/commit/{upstream_sha}">Chile Digital Inclusion@{upstream_sha[:7]}</a>.</p>'
              '<p>TechScope Chile · Investigación y datos abiertos por <a href="https://selguetagodoy.github.io/">Sebastián Elgueta Godoy</a>. '
              f'<a href="{UPSTREAM}">Repositorio científico, metodología y versiones citables</a> · <a href="{DOI}">DOI 10.5281/zenodo.22921190</a> · '
              '<a href="data/manifest.json">Manifiesto SHA-256 de esta publicación</a>.</p></footer>')
    html = html.replace("</main>", footer + "</main>", 1)
    # Cache-bust dashboard assets with the upstream commit.
    html = re.sub(r'(assets/(?:dashboard|connectivity-trends)\.(?:js|css))\?v=[^"]+', r"\1?v=" + upstream_sha[:10], html)
    write(dest / "index.html", html)

    css = dest / "assets/dashboard.css"
    write(css, read(css) + '''
.ts-native-header{display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;padding:14px clamp(16px,4vw,56px);border-bottom:1px solid #dfe3e8;background:#fff}.ts-native-brand{display:flex;align-items:center;gap:12px;color:#17354a;text-decoration:none}.ts-native-brand strong,.ts-native-brand small{display:block}.ts-native-brand small{font-size:10px;letter-spacing:.06em;color:#526b79}.ts-native-header nav{display:flex;flex-wrap:wrap;gap:16px}.ts-native-header nav a{font-size:13px;font-weight:650;color:#17354a;text-decoration:none}.ts-native-header nav a[aria-current]{text-decoration:underline;text-underline-offset:5px}.ts-native-header a:focus-visible{outline:3px solid #187c83;outline-offset:3px}.ts-breadcrumb{padding:8px clamp(16px,4vw,56px);font-size:12px;color:#526b79;background:#fff;border-bottom:1px solid #eef0f3}.ts-breadcrumb a{color:#17354a}@media(max-width:620px){.ts-native-header{padding:10px 16px;gap:8px}.ts-native-header nav{gap:10px 14px}.ts-native-brand img{width:30px;height:30px}.ts-breadcrumb{display:none}}
''')

    # Navigation entry points across TechScope.
    link = '<a href="' + BASE + ROUTE + '">Conectividad y 5G</a>'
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
        amended = re.sub(r"(<a\b[^>]*>Estadísticas y Atlas</a>)", r"\1" + link, n, count=1)
        if n != amended:
            write(p, h[:nav.start()] + amended + h[nav.end():])
            updated += 1
    already = sum(1 for p in site.glob("*.html") if link in read(p))
    if not updated and not already:
        raise ContractError("No TechScope navigation entry was installed")
    home = site / "index.html"
    h = read(home)
    if 'id="connectivity-spotlight"' not in h:
        anchor = '<div class="hero-actions">'
        if anchor not in h:
            raise ContractError("Missing home navigation anchor")
        h = h.replace(anchor, anchor + '<a id="connectivity-spotlight" class="button" href="' + BASE + ROUTE + '">Explorar conectividad y 5G →</a>', 1)
        write(home, h)
    lead = insights[0]
    block = ('<section id="connectivity-module-link" class="wrap"><p><a class="button" href="' + BASE + ROUTE + '">Explorar conectividad, 5G y brechas comunales →</a> '
             '<span class="connectivity-module-teaser">' + escape(lead.title) + " · " + escape(lead.period) + "</span></p></section>")
    for route in ("telecomunicaciones", "datos", "territorio", "datasets", "fuentes", "comparador"):
        p = site / route / "index.html"
        if not p.is_file():
            continue
        h = read(p)
        h = re.sub(r'<section id="connectivity-module-link"[\s\S]*?</section>', "", h)
        m = re.search(r"<main\b[^>]*>", h)
        if m:
            write(p, h[:m.end()] + block + h[m.end():])
    # Territorial fiches: deep link with the commune (or region) preselected.
    master_rows = {int(float(r["comuna"])): r for r in csv_rows(source / MASTER)}
    regions = {int(float(r["region"])) for r in master_rows.values()}
    fiches = 0
    for page in (site / "territorio").glob("*/index.html") if (site / "territorio").is_dir() else []:
        code = page.parent.name
        if not code.isdigit():
            continue
        num = int(code)
        if len(code) == 5 and num in master_rows:
            r = master_rows[num]
            href = f"{BASE}{ROUTE}?ind=hogares_sin_internet_pct&c={num}&cmp={num}#explorar"
            text = f"Ver {escape(r['comuna_nombre'])} en el observatorio de conectividad: mapa, ranking, velocidad observada y comparador →"
        elif len(code) <= 2 and num in regions:
            href = f"{BASE}{ROUTE}?ind=hogares_sin_internet_pct&reg={num}#explorar"
            text = "Ver las comunas de esta región en el observatorio de conectividad →"
        else:
            continue
        h = read(page)
        h = re.sub(r'<p id="connectivity-fiche-link"[\s\S]*?</p>', "", h)
        m = re.search(r"<main\b[^>]*>", h)
        if m:
            write(page, h[:m.end()] + f'<p id="connectivity-fiche-link" class="connectivity-fiche-link"><a href="{href}">{text}</a></p>' + h[m.end():])
            fiches += 1
    print("Territorial fiches linked:", fiches)
    # The runtime home renderer replaces hero-actions; retain the native CTA.
    nav_script = site / "assets/navigation.js"
    nav_js = read(nav_script)
    old = """if(actions)actions.innerHTML='<a class="button" href="radar/">Explorar el radar &rarr;</a>';"""
    new = """if(actions)actions.innerHTML='<a class="button" href="radar/">Explorar el radar &rarr;</a><a id="connectivity-spotlight" class="button" href="conectividad/">Explorar conectividad y 5G &rarr;</a>';"""
    if old in nav_js:
        write(nav_script, nav_js.replace(old, new, 1))
    elif new not in nav_js:
        raise ContractError("Home runtime navigation changed; verify connectivity CTA")
    h = read(home)
    h = re.sub(r"(assets/navigation\.js\?v=)[^\"]+", r"\g<1>20261203-connectivity", h)
    write(home, h)
    search_record(site, build_date)

    sitemap = site / "sitemap.xml"
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", ns)
    tree = ET.parse(sitemap)
    root = tree.getroot()
    entry = next((u for u in root.findall(f"{{{ns}}}url") if u.findtext(f"{{{ns}}}loc") == BASE + ROUTE), None)
    if entry is None:
        entry = ET.SubElement(root, f"{{{ns}}}url")
        ET.SubElement(entry, f"{{{ns}}}loc").text = BASE + ROUTE
    lastmod = entry.find(f"{{{ns}}}lastmod")
    if lastmod is None:
        lastmod = ET.SubElement(entry, f"{{{ns}}}lastmod")
    lastmod.text = build_date
    tree.write(sitemap, encoding="utf-8", xml_declaration=True)

    manifest = {
        "generated": build_date, "route": BASE + ROUTE, "upstream_repository": UPSTREAM, "upstream_commit": upstream_sha, "doi": DOI,
        "contract": contract, "insights": len(insights),
        "files": [{"path": rel, "bytes": (dest / rel).stat().st_size, "sha256": hashlib.sha256((dest / rel).read_bytes()).hexdigest()} for rel in published],
    }
    write(dest / "data/manifest.json", json.dumps(manifest, ensure_ascii=False, indent=1))
    print(f"Connectivity native route built: {dest}; navigation links: {updated}; insights: {len(insights)}; files: {len(published)}")
    print("Upstream:", upstream_sha)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--site", type=Path, default=Path("site"))
    p.add_argument("--source", type=Path, required=True)
    args = p.parse_args()
    build(args.site, args.source)
