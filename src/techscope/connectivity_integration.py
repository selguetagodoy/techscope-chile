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

def scatter_svg(points, ylabel, yunit, y_max, high_is_concern=False):
    w, h, left, top, right, bottom = 640, 340, 64, 34, 20, 56
    pw, ph = w-left-right, h-top-bottom
    sx = lambda x: left + pw*x/100
    sy = lambda y: top + ph*(1-y/y_max)
    xm, ym = statistics.median(p[1] for p in points), statistics.median(p[2] for p in points)
    critical = lambda x,y: x>xm and (y>ym if high_is_concern else y<ym)
    count = sum(critical(x,y) for _,x,y in points)
    qy = top if high_is_concern else sy(ym)
    qh = sy(ym)-top if high_is_concern else top+ph-sy(ym)
    shade = f'<rect x="{sx(xm):.2f}" y="{qy:.2f}" width="{left+pw-sx(xm):.2f}" height="{qh:.2f}" fill="#f4e7df"/>'
    grid = []
    for i in range(6):
        x, y = i*20, i*y_max/5
        grid.append(f'<line x1="{sx(x):.2f}" x2="{sx(x):.2f}" y1="{top}" y2="{top+ph}" stroke="#e5eaf0"/><text x="{sx(x):.2f}" y="{top+ph+19}" text-anchor="middle">{x}</text>')
        grid.append(f'<line x1="{left}" x2="{left+pw}" y1="{sy(y):.2f}" y2="{sy(y):.2f}" stroke="#e5eaf0"/><text x="{left-9}" y="{sy(y)+4:.2f}" text-anchor="end">{fmt(y,0)}</text>')
    dots = []
    for row,x,y in points:
        name = row["comuna_nombre"]
        color = "#a8432b" if critical(x,y) else "#087e78"
        dots.append(f'<circle cx="{sx(x):.2f}" cy="{sy(y):.2f}" r="3.2" fill="{color}" fill-opacity=".62"><title>{escape(name)}: {fmt(x,1)} % rural; {fmt(y,1)} {escape(yunit)}</title></circle>')
    median_lines = f'<path d="M {sx(xm):.2f} {top} V {top+ph} M {left} {sy(ym):.2f} H {left+pw}" stroke="#53677c" stroke-width="1.5" stroke-dasharray="5 4" fill="none"/>'
    label = f'{ylabel} frente a ruralidad de hogares, {len(points)} comunas. Medianas: {fmt(xm,1)} por ciento rural y {fmt(ym,1)} {yunit}.'
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label,quote=True)}" style="display:block;width:100%;height:auto;font-size:12px;fill:#43566b">{shade}{"".join(grid)}{median_lines}{"".join(dots)}<text x="{left}" y="16" font-weight="600" fill="#a8432b">Cuadrante destacado: {count} comunas</text><text x="{left+pw/2}" y="{h-8}" text-anchor="middle">Hogares rurales (%)</text><text x="12" y="{top+ph/2}" text-anchor="middle" transform="rotate(-90 12 {top+ph/2})">{escape(ylabel)} ({escape(yunit)})</text></svg>'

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
    def card(points,title,unit,note,maximum,high_is_concern=False):
        if not points:
            return f'<article class="panel"><h3>{escape(title)}</h3><p>Sin datos comparables.</p></article>'
        rho=spearman(points)
        stat="N/D" if rho is None else fmt(rho,2)
        xm,ym=statistics.median(p[1] for p in points),statistics.median(p[2] for p in points)
        critical=[(row,x,y) for row,x,y in points if x>xm and (y>ym if high_is_concern else y<ym)]
        extreme=max(points,key=lambda p:p[2]) if high_is_concern else min(points,key=lambda p:p[2])
        rural=max(points,key=lambda p:p[1])
        direction="una proporción de hogares sin Internet superior" if high_is_concern else "una velocidad observada inferior"
        summary=f'Ruralidad superior a la mediana y {direction} a la mediana de su universo.'
        examples=f'<dl class="scatter-examples"><div><dt>Extremo del indicador</dt><dd>{escape(extreme[0]["comuna_nombre"])} · {fmt(extreme[2],1)} {escape(unit)}</dd></div><div><dt>Mayor ruralidad</dt><dd>{escape(rural[0]["comuna_nombre"])} · {fmt(rural[1],1)} %</dd></div></dl>'
        return f'<article class="panel trend-panel scatter-panel"><div class="panel-header"><h3>{escape(title)}</h3><p>{len(points)} comunas · Spearman ρ = {stat}</p></div><div class="scatter-callout"><strong>{len(critical)} comunas</strong><p>{escape(summary)}</p></div><div class="trend-chart">{scatter_svg(points,title,unit,maximum,high_is_concern)}</div>{examples}<p class="trend-note">Medianas: ruralidad {fmt(xm,1)} %; {fmt(ym,1)} {escape(unit)}. {escape(note)} Los empates con la mediana no se incluyen en el cuadrante destacado.</p></article>'
    charts=card(access,"Hogares sin Internet","%","Censo/Atlas 2024. Asociación ecológica descriptiva, no causal; cada comuna pesa igual.",max(10,math.ceil(max((p[2] for p in access),default=0)/10)*10),True)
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


def premium_editorial(html, period, values, latest_quality):
    # The public edition remains independent from the scientific legacy page.

    hero = '<header class="hero"><div class="hero-inner"><div><p class="eyebrow">Observatorio de conectividad · Chile</p><h1>Conectividad e infraestructura digital en Chile</h1><p>Datos para comprender la transición tecnológica, las desigualdades territoriales y el desempeño de las redes. Una mirada nacional y comunal, con fuentes abiertas y metodología reproducible.</p><div class="hero-actions-editorial"><a href="#explorar">Explorar el territorio</a><a href="#datos-abiertos">Consultar datos abiertos</a></div></div><div class="hero-stat"><strong>346</strong><span>comunas analizadas</span><small>SUBTEL · '+escape(period)+'<br>OOKLA · '+escape(latest_quality["period"])+'</small></div></div></header>'
    html, n = re.subn(r'<header class="hero">[\s\S]*?</header>', lambda _:hero, html, count=1)
    if n != 1:
        raise RuntimeError("Missing editorial hero")
    nav = '<nav class="dashboard-nav" aria-label="Secciones del observatorio"><a href="#panorama">01 · Panorama</a><a href="#hallazgos-editoriales">02 · Hallazgos</a><a href="#explorar">03 · Atlas</a><a href="#territorial-comparison">04 · Comparador</a><a href="#inteligencia-territorial">05 · Brechas</a><a href="#contexto">06 · Mercado</a><a href="#datos-abiertos">07 · Datos abiertos</a></nav>'
    html, n = re.subn(r'<nav class="dashboard-nav"[^>]*>[\s\S]*?</nav>',lambda _:nav,html,count=1)
    if n != 1:
        raise RuntimeError("Missing editorial navigation")
    gap = values["accesses_5g"]-values["accesses_4g"]
    gaplabel = ("+" if gap>0 else "−" if gap<0 else "")+fmt(abs(gap))
    urban, rural = values["fixed_household_penetration_urban"], values["fixed_household_penetration_rural"]
    items = [
        ("01 / ADOPCIÓN","La relación entre 5G y 4G",gaplabel+" conexiones",f"Diferencia 5G menos 4G en {period}. Son conexiones, no personas únicas.","data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv","Serie mensual SUBTEL"),
        ("02 / TERRITORIO","La brecha urbano-rural",fmt(urban-rural,1)+" pp",f"Estimación de penetración fija: {fmt(urban,1)} % urbana frente a {fmt(rural,1)} % rural. No son hogares únicos observados.","data/subtel_sector_2026/sector_snapshot_2026q3.csv","Indicadores SUBTEL"),
        ("03 / DESEMPEÑO","Velocidad móvil observada",fmt(float(latest_quality["download_mbps_test_weighted"]),2)+" Mbps",f"Ookla {latest_quality['period']}, {fmt(float(latest_quality['tests']))} tests. Media ponderada por tests; no mide exclusivamente 5G.","data/ookla/chile_2024q1_2026q3_longitudinal.csv","Serie trimestral Ookla"),
    ]
    findings='<section class="editorial-section" id="hallazgos-editoriales"><header><h2>Claves del último corte</h2><span>LECTURA EJECUTIVA / 01—03</span></header><div class="insight-strip">'+''.join(f'<article><div class="insight-kicker">{escape(kicker)}</div><h3>{escape(title)}</h3><div class="insight-number">{escape(value)}</div><p>{escape(note)}</p><a href="{url}" download>{escape(label)} →</a></article>' for kicker,title,value,note,url,label in items)+'</div></section>'
    html, n = re.subn(r'<section class="insight-strip"[^>]*>[\s\S]*?</section>',"",html,count=1)
    if n != 1 or '<div class="trend-grid">' not in html:
        raise RuntimeError("Missing editorial insights anchor")
    html = html.replace('<div class="trend-grid">',findings+'<div class="trend-grid">',1)
    # A sensible default sample threshold; keep the zero option available to researchers.
    html = html.replace('<option value="30">30 tests</option>','<option value="30" selected>30 tests</option>',1)
    # Annotate downloadable resources by their actual format rather than decorative labels.
    html = re.sub(r'(<li><a href="([^"]+)" download>[^<]+</a>)(</li>)',lambda m:m.group(1)+'<span class="dataset-meta">'+escape(Path(m.group(2)).suffix.lstrip(".").upper())+' · DESCARGA</span>'+m.group(3),html)
    source_note='<p class="editorial-sources">Fuentes primarias: <a href="https://www.subtel.gob.cl/estudios-y-estadisticas/internet/">SUBTEL</a> · <a href="https://censo2024.ine.gob.cl/">Censo 2024 / INE</a> · <a href="https://github.com/teamookla/ookla-open-data">Ookla Open Data</a> · <a href="https://doi.org/10.5281/zenodo.22921190">Repositorio científico / DOI</a>. Los universos estadísticos difieren; consultar cada ficha metodológica.</p>'
    html = html.replace('<section class="editorial-section"',source_note+'<section class="editorial-section"',1)
    # Editorial urban/rural evidence: proportional bars with explicit denominators and accessible text.
    if not all(math.isfinite(x) and 0 <= x <= 100 for x in (urban,rural)):
        raise RuntimeError("Invalid urban/rural penetration percentages")
    gap_rows = []
    for label,value in (("Urbano",urban),("Rural",rural)):
        gap_rows.append(f'<div class="gap-row"><span>{label}</span><div class="gap-track" aria-hidden="true"><span style="width:{value:.4f}%"></span></div><strong>{fmt(value,1)} %</strong></div>')
    gap_panel = f'<article class="gap-editorial" aria-labelledby="gap-editorial-title"><div class="gap-context"><p class="eyebrow dark">ACCESO FIJO / SUBTEL</p><h3 id="gap-editorial-title">El territorio sigue marcando la diferencia</h3><div class="gap-number">{fmt(urban-rural,1)} <span>pp</span></div><p>Brecha urbano-rural estimada en {escape(period)}. No corresponde a un conteo de hogares únicos observados.</p></div><div class="gap-chart"><p>Penetración de Internet fija por zona (%)</p>{"".join(gap_rows)}<div class="gap-axis" aria-hidden="true"><span>0</span><span>25</span><span>50</span><span>75</span><span>100</span></div><a href="data/subtel_sector_2026/sector_snapshot_2026q3.csv" download>Consultar datos de SUBTEL →</a></div></article>'
    html = html.replace(findings,findings+gap_panel,1)
    # Pre-render headline numbers so the initial page and discovery tools see real values.
    for key,value in {"lead-5g":fmt(values["accesses_5g"]/1e6,2)+" M","lead-share":fmt(100*values["accesses_5g"]/values["mobile_internet_all_technologies"],1)+"%","lead-speed":fmt(float(latest_quality["download_mbps_test_weighted"]),2)+" Mbps","lead-latency":fmt(float(latest_quality["latency_ms_test_weighted"]),1)+" ms"}.items():
        html = re.sub(r'(id="'+key+r'"[^>]*>)[^<]*(</div>)',lambda m:m.group(1)+escape(value)+m.group(2),html,count=1)
    return html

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
    from .dark_signal_map import optimize_dashboard
    dashboard=dest/'assets/dashboard.js'
    dashboard_js = optimize_dashboard(read(dashboard))
    # Lossless CSV transport. d3.csvParse retains the original d3.csv semantics.
    csv_names = [name for name in FILES if name.endswith(".csv")]
    for name in csv_names:
        csv_path = dest/name
        raw_csv = csv_path.read_bytes()
        packed_csv = gzip.compress(raw_csv, compresslevel=6, mtime=0)
        if gzip.decompress(packed_csv) != raw_csv:
            raise RuntimeError("Lossless CSV compression check failed")
        csv_path.with_suffix(".csv.gz").write_bytes(packed_csv)
    dashboard_js = dashboard_js.replace("d3.csv(", "loadCompressedCsv(")
    helper = """async function loadCompressedCsv(url) {
      if (typeof DecompressionStream !== 'undefined') {
        try {
          const r = await fetch(url+'.gz');
          if (r.ok && r.body) return d3.csvParse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text());
        } catch (e) { /* original CSV fallback */ }
      }
      return d3.csv(url);
    }
    """
    write(dashboard, helper+dashboard_js)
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
    # Critical libraries are local, versioned and licensed; no CDN needed.
    html = re.sub(r'<link[^>]*rel="preconnect"[^>]*href="https://(?:unpkg\.com|cdn\.jsdelivr\.net|fonts\.googleapis\.com|fonts\.gstatic\.com)"[^>]*>', '', html)
    html = re.sub(r'<link[^>]*href="https://unpkg\.com/leaflet@1\.9\.4/dist/leaflet\.css"[^>]*>', '<link rel="stylesheet" href="../assets/vendor/leaflet/leaflet.css">', html)
    html = re.sub(r'<script[^>]*src="https://unpkg\.com/leaflet@1\.9\.4/dist/leaflet\.js"[^>]*></script>', '<script src="../assets/vendor/leaflet/leaflet.js"></script>', html)
    html = re.sub(r'<script[^>]*src="https://cdn\.jsdelivr\.net/npm/d3@7"[^>]*></script>', '<script src="../assets/vendor/d3/d3.min.js"></script>', html)
    # Preserve script execution order while allowing HTML parsing to finish.
    html = re.sub(r'<script(?![^>]*\bdefer\b)([^>]*src="(?:\.\./assets/vendor/(?:leaflet/leaflet\.js|d3/d3\.min\.js)|assets/(?:dashboard|connectivity-trends)\.js)(?:\?[^"]*)?"[^>]*)>', r'<script defer\1>', html)
    for asset in ("leaflet/leaflet.css", "leaflet/leaflet.js", "d3/d3.min.js"):
        if not (site/"assets/vendor"/asset).is_file():
            raise RuntimeError("Critical local asset missing: "+asset)
    html = html.replace('<html lang="es">', '<html lang="es-CL">')
    html = re.sub(r'<title>.*?</title>', '<title>Conectividad e infraestructura digital | TechScope Chile</title>', html, count=1)
    html = re.sub(r'<link[^>]+rel="canonical"[^>]*>', '', html)
    html = html.replace('</head>', '<link rel="canonical" href="'+BASE+ROUTE+'">\n</head>', 1)
    from .navigation import nav
    brand = '<header class="ts-native-header ds-native-global"><a class="ts-native-brand" href="../"><img src="../assets/brand.svg" width="28" height="28" alt=""><span><strong>techscope.</strong><small>Inteligencia digital de Chile</small></span></a><details class="ds-native-menu" open><summary>Menú principal</summary>'+nav("../","conectividad")+'</details><a class="ds-native-search" href="../buscar/" aria-label="Buscar en TechScope">Buscar</a><a class="ds-native-sources" href="../fuentes/">Fuentes</a></header>'
    html = html.replace('<body>', '<body>\n'+brand, 1)
    html = re.sub(r'<a class="platform-back"[^>]*>.*?</a>', '', html, count=1)
    html = html.replace('</main>', '<footer class="footer-note"><p>TechScope Chile · Investigación y datos abiertos por <a href="https://selguetagodoy.github.io/">Sebastián Elgueta Godoy</a>. <a href="https://github.com/selguetagodoy/Chile-Digital-Inclusion">Repositorio científico, metodología y versiones citables.</a></p></footer></main>', 1)
    html, count = re.subn(r'<section class="insight-strip"[^>]*>[\s\S]*?</section>', lambda _: editorial_html(period, values, latest_quality), html, count=1)
    if count != 1:
        raise RuntimeError("Missing dashboard insight section")
    intelligence, intelligence_meta = territorial_intelligence(source, dest)
    import os
    from .territorial_atlas import integrate as integrate_atlas
    private = os.environ.get("TECHSCOPE_ATLAS_PRIVATE_PREVIEW") == "1"
    if private and os.environ.get("CI"):
        raise RuntimeError("Private RNC research cannot be built in CI")
    instruments, instrument_files = integrate_atlas(dest, source, private)
    if private:
        html = html.replace("</head>", '<meta name="robots" content="noindex,nofollow"></head>', 1)
    html = html.replace("</main>", intelligence+instruments+open_data_html()+"</main>", 1)
    html = html.replace('<nav class="dashboard-nav" aria-label="Secciones del observatorio">', '<nav class="dashboard-nav" aria-label="Secciones del observatorio"><a href="#inteligencia-territorial">Brechas territoriales</a>', 1)
    html = html.replace('<nav class="dashboard-nav" aria-label="Secciones del observatorio">', '<nav class="dashboard-nav" aria-label="Secciones del observatorio"><a href="#datos-abiertos">Datos abiertos</a>', 1)
    html = premium_editorial(html, period, values, latest_quality)
    html = html.replace('<a href="#datos-abiertos">07 · Datos abiertos</a></nav>', '<a href="#atlas-integrado">07 · Atlas territorial</a><a href="#datos-abiertos">08 · Datos abiertos</a></nav>', 1)
    # Native mobile section index; desktop retains the original horizontal navigation.
    nav_match = re.search(r'<nav class="dashboard-nav"[^>]*>([\s\S]*?)</nav>', html)
    if not nav_match:
        raise RuntimeError("Editorial navigation missing")
    mobile_nav = '<details class="mobile-section-index"><summary>Explorar secciones <span aria-hidden="true">08 / ÍNDICE</span></summary><nav aria-label="Índice móvil del observatorio">'+nav_match.group(1)+'</nav></details>'
    html = html[:nav_match.end()]+mobile_nav+html[nav_match.end():]
    # Keep the authorship footer after the scientific content.
    footer = re.search(r'<footer class="footer-note">[\s\S]*?</footer>',html)
    if footer:
        html = html[:footer.start()]+html[footer.end():]
        html = html.replace("</main>",footer.group()+"</main>",1)
    revision = subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"],text=True).strip()
    manifest = {"source_repository":"https://github.com/selguetagodoy/Chile-Digital-Inclusion","source_commit":revision,"subtel_period":period,"ookla_period":latest_quality["period"],"statistical_communes":346,"cartographic_communes":345,"files":[{"path":name,"bytes":(dest/name).stat().st_size,"sha256":hashlib.sha256((dest/name).read_bytes()).hexdigest()} for name in FILES if name.startswith(("data/","geo/"))]}
    derived = dest/"data/territorial-insights.csv"
    manifest["territorial_intelligence"] = intelligence_meta
    manifest["files"].extend(instrument_files)
    for name in csv_names:
        packed=(dest/name).with_suffix(".csv.gz")
        manifest["files"].append({"path":packed.relative_to(dest).as_posix(),"bytes":packed.stat().st_size,"sha256":hashlib.sha256(packed.read_bytes()).hexdigest()})
    manifest["files"].append({"path":"data/territorial-insights.csv","bytes":derived.stat().st_size,"sha256":hashlib.sha256(derived.read_bytes()).hexdigest()})
    manifest["geometry_transport"] = {"path":"geo/chile_communes.geojson.gz","bytes":len(packed_geo),"sha256":hashlib.sha256(packed_geo).hexdigest(),"original_bytes":len(raw_geo),"lossless":True}
    write(dest/"manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    # Version static assets by their actual content, not by a fixed date.
    for name in FILES[:3]:
        version = hashlib.sha256((dest/name).read_bytes()).hexdigest()[:12]
        html = re.sub(re.escape(name)+r'(?:\?v=[^"\s]+)?', name+"?v="+version, html)
    graph = {"@context":"https://schema.org","@graph":[{"@type":"Dataset","@id":BASE+ROUTE+"#communal-dataset","name":"Conectividad e inclusión digital comunal de Chile","description":"Maestro estadístico de 346 comunas que distingue conexiones, infraestructura registrada, condiciones de hogares y desempeño observado.","url":BASE+ROUTE,"creator":{"@id":"https://selguetagodoy.github.io/#person"},"spatialCoverage":{"@type":"Place","name":"Chile"},"distribution":{"@type":"DataDownload","contentUrl":BASE+ROUTE+FILES[4],"encodingFormat":"text/csv"}},{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"TechScope Chile","item":BASE},{"@type":"ListItem","position":2,"name":"Conectividad","item":BASE+ROUTE}]}]}
    graph["@graph"][0]["distribution"] = [{"@type":"DataDownload","contentUrl":BASE+ROUTE+f["path"],"encodingFormat":"text/csv" if f["path"].endswith(".csv") else "application/geo+json" if f["path"].endswith(".geojson") else "application/json" if f["path"].endswith(".json") else "text/plain"} for f in manifest["files"] if f["path"].endswith((".csv",".geojson",".json",".md")) and not (private and f["path"].startswith("data/territorial-atlas/"))]
    html = html.replace("</head>", '<script id="connectivity-discovery" type="application/ld+json">'+json.dumps(graph,ensure_ascii=True)+"</script></head>",1)
    mobile_script = """(()=>{const index=document.querySelector('.mobile-section-index');if(index)index.addEventListener('click',e=>{if(e.target.closest('a'))index.open=false});const tables=document.querySelectorAll('.finance-scroll table');function labelRows(table){const heads=[...table.querySelectorAll('thead th')].map(h=>h.textContent.trim());for(const row of table.querySelectorAll('tbody tr')){[...row.cells].forEach((cell,i)=>{if(cell.dataset.column!==heads[i])cell.dataset.column=heads[i]||'';})}}for(const table of tables){labelRows(table);new MutationObserver(()=>labelRows(table)).observe(table,{childList:true,subtree:true});}})();"""
    html = html.replace("</body>",'<script>'+mobile_script+'</script></body>',1)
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
    write(css, read(css)+'''
/* TechScope editorial design system — v1, 2026-12. */
:root{--bg:#f7f6f2;--surface:#fffefa;--text:#101d30;--muted:#536273;--line:#d7dcd9;--accent:#164e63;--accent-soft:#e4efed;--shadow:none;--jade:#087e78;--copper:#a8432b;--serif:"Source Serif 4",Georgia,serif;--sans:"Inter",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,monospace}
html{scroll-padding-top:84px}body{font-family:var(--sans);font-size:15px;line-height:1.55;background:var(--bg)}a{color:var(--accent);text-underline-offset:3px}main{max-width:1480px;padding:0 clamp(20px,4vw,64px) 60px}.ts-native-header{padding:16px clamp(20px,4vw,64px);border-bottom:1px solid #c9d1d1;background:var(--surface)}.ts-native-brand strong{letter-spacing:.08em;font-size:14px}.ts-native-brand small{font-family:var(--mono);letter-spacing:.025em;font-size:9px}.ts-native-header nav a{font-weight:550}.ts-native-header nav a[aria-current]{color:var(--jade)}
.hero{background:#101d30;color:#fff;padding:42px clamp(20px,4vw,64px) 38px;border-bottom:5px solid #087e78}.hero-inner{max-width:1352px;display:grid;grid-template-columns:minmax(0,2.5fr) minmax(180px,1fr);gap:48px;align-items:center}.hero .eyebrow{font-family:var(--mono);font-size:11px;letter-spacing:.1em;opacity:1;color:#a9d6d0;margin:0 0 15px}.hero h1{font-family:var(--serif);font-weight:500;font-size:clamp(38px,4.4vw,67px);line-height:1.04;letter-spacing:-.035em;max-width:900px}.hero p{font-size:15px;line-height:1.6;max-width:720px;color:#d2dde4;margin:16px 0 0}.hero-stat{border-left:1px solid #4b6573;padding:12px 0 12px 30px}.hero-stat strong{display:block;font-family:var(--serif);font-size:clamp(54px,6vw,96px);line-height:1;font-weight:450;letter-spacing:-.055em;color:#a9d6d0}.hero-stat span{font-size:13px;color:#e0e9ef}.hero-stat small{display:block;font-family:var(--mono);font-size:10px;color:#c1d1dc;margin-top:16px;line-height:1.8}.hero-actions-editorial{display:flex;flex-wrap:wrap;gap:12px;margin-top:22px}.hero-actions-editorial a{font-size:13px;font-weight:600;padding:9px 13px;color:#e8f3f3;border:1px solid #607985;text-decoration:none}.hero-actions-editorial a:first-child{background:#a9d6d0;color:#101d30;border-color:#a9d6d0}.hero-actions-editorial a:hover{outline:2px solid #a9d6d0;outline-offset:2px}
.dashboard-nav{position:sticky;top:0;z-index:1000;background:var(--bg);margin:0 0 26px;padding:12px 0;gap:0;border-bottom:1px solid #b9c5c6;flex-wrap:nowrap;overflow:auto;scrollbar-width:thin}.dashboard-nav a{background:transparent;border:0;border-radius:0;white-space:nowrap;font-size:12px;padding:8px 13px;font-weight:600;color:#164e63}.dashboard-nav a:first-child{padding-left:0}.dashboard-nav a:hover{text-decoration:underline;background:transparent}.section-heading{margin:36px 0 16px;border-top:1px solid #bac7c7;padding-top:18px;align-items:end}.section-heading h2,.detail h2{font-family:var(--serif);font-size:clamp(27px,2.7vw,40px);font-weight:550;line-height:1.15;letter-spacing:-.025em}.section-heading .eyebrow{font-family:var(--mono);font-size:10px;font-weight:500;letter-spacing:.1em;color:#08746f;opacity:1}.section-heading>p{font-size:13px;max-width:470px;line-height:1.6}.card,.panel,.detail-item{border-radius:2px;box-shadow:none}.kpis{gap:0;border-top:2px solid #164e63;border-bottom:1px solid var(--line);background:var(--surface);margin:0 0 28px}.kpis .card{border:0;border-right:1px solid var(--line);border-top:0;padding:20px 20px 18px;background:transparent}.kpis .card:last-child{border-right:0}.card .label{font-family:var(--mono);font-weight:500;letter-spacing:.05em;font-size:10px;color:#536273}.card .value,.lead-kpis .card .value{font-variant-numeric:tabular-nums;font-size:clamp(28px,3vw,44px);font-weight:650;line-height:1.12;letter-spacing:-.055em;color:#101d30;margin-top:10px}.card .note{font-size:12px;line-height:1.45;margin-top:8px}.lead-kpis .card:first-child .value{color:#087e78}
.editorial-section{margin:30px 0}.editorial-section>header{display:flex;align-items:baseline;gap:18px;justify-content:space-between;border-bottom:1px solid #bcc8c8;padding:0 0 10px;margin-bottom:14px}.editorial-section>header h2{font-family:var(--serif);font-weight:550;font-size:31px;margin:0;letter-spacing:-.03em}.editorial-section>header span{font-family:var(--mono);font-size:10px;color:var(--muted)}.insight-strip{gap:0;border:1px solid var(--line);background:var(--surface);margin:0}.insight-strip article{border:0;border-right:1px solid var(--line);border-radius:0;padding:22px 24px;position:relative;background:transparent}.insight-strip article:last-child{border-right:0}.insight-strip .insight-kicker{font-family:var(--mono);font-size:10px;color:#08746f;letter-spacing:.07em}.insight-strip h3{font-family:var(--serif);font-size:22px;font-weight:550;margin:10px 0;line-height:1.2}.insight-number{font-size:clamp(29px,3.4vw,44px);font-weight:650;line-height:1.1;color:#164e63;letter-spacing:-.05em;font-variant-numeric:tabular-nums;margin:10px 0}.insight-strip p{font-size:13px;line-height:1.6;color:#536273}.insight-strip a{display:inline-block;margin-top:10px;font-size:12px;font-weight:600}
.trend-grid{gap:22px}.trend-panel{border-top:2px solid #164e63}.panel-header{padding:19px 21px 14px}.panel-header h2,.panel-header h3{font-family:var(--serif);font-size:23px;line-height:1.2;font-weight:550;margin:0;letter-spacing:-.015em}.panel-header p{line-height:1.5;font-size:13px}.trend-chart{min-height:0;padding:14px 17px}.trend-chart svg{width:100%;height:auto;overflow:visible}.trend-chart svg text{font-family:var(--sans);font-size:12px;font-variant-numeric:tabular-nums}.trend-chart svg .domain{stroke:#a5b6b8}.trend-chart svg .tick line{stroke:#c8d1d0}.trend-note{font-size:12px;padding:0 21px;line-height:1.6}.trend-link{font-weight:600;margin:0 21px 18px}.trend-range select,.trend-panel select{min-width:0;max-width:100%}
.toolbar{background:#e9eeeb;border:1px solid #cbd6d2;padding:20px;gap:8px;margin:12px 0 20px}.toolbar-group{gap:12px;grid-template-columns:repeat(4,minmax(0,1fr));align-items:end}.toolbar-group>div{min-width:0}.toolbar label,label{font-weight:600;font-size:12px;color:#354c59}.toolbar select,.toolbar input,select,input{border-radius:3px;background:#fffefa;border:1px solid #aebdc0;font-size:13px;min-height:42px}.quick-actions button,.export-control button,#territorial-comparison button{border-radius:3px;min-height:42px;font-weight:600;font-size:12px}.quick-actions button{background:var(--surface);border:1px solid #b6c5c5}.quick-actions button:hover,.map-views button:hover{background:#dcebe8}.export-control button{background:#164e63;border-color:#164e63;width:100%}.status{font-size:12px;line-height:1.5}.workspace{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:22px}.workspace .panel{border-top:2px solid #164e63}.workspace .panel-header{min-height:102px}.map-views{gap:5px;margin-top:13px}.map-views button{border-radius:2px;font-size:11px;padding:7px 9px;border-color:#b6c5c5}.map-views button[aria-pressed=true]{background:#164e63;color:white}#map{height:660px!important;max-height:660px!important;background:#e5ece9}.leaflet-tile-pane{filter:saturate(.32) contrast(.88) brightness(1.08)}.legend{box-shadow:none;border:1px solid #aebdc0;border-radius:3px;max-width:205px;font-size:11px;line-height:1.4}.ranking{padding:0 20px 15px;max-height:660px}.ranking th{position:sticky;top:0;background:var(--surface);z-index:1}.ranking td{font-size:13px;padding:13px 4px}.ranking-bar{height:6px;background:#e0e8e7;border-radius:0}.ranking-bar i{background:#087e78;border-radius:0}.ranking td.value-cell{font-size:15px;color:#164e63}.detail{padding:25px;margin:28px 0;border-top:2px solid #164e63}.detail-grid{gap:0;border-top:1px solid var(--line);border-left:1px solid var(--line)}.detail-item{padding:16px;border:0;border-bottom:1px solid var(--line);border-right:1px solid var(--line);background:var(--surface)}.detail-item span{font-size:10px;font-family:var(--mono);letter-spacing:.035em;color:#536273}.detail-item strong{font-size:24px;letter-spacing:-.04em;font-variant-numeric:tabular-nums;color:#164e63}.detail-item small{line-height:1.5}#territorial-comparison .toolbar-group{grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#territorial-comparison #comparison-result{grid-template-columns:repeat(4,minmax(0,1fr))}#territorial-comparison .detail-item:first-child{background:#e4efed}#territorial-comparison .quick-actions{margin:14px 0}#territorial-comparison #compare-share{background:#164e63;color:#fff}#territorial-comparison #compare-export{background:var(--surface)}#territorial-comparison button:disabled{opacity:.5;cursor:not-allowed}
#inteligencia-territorial .trend-grid{margin-top:20px}#inteligencia-territorial .trend-panel{background:#fffefa}#inteligencia-territorial .trend-chart{padding:10px 12px}#inteligencia-territorial .finance-scroll table{min-width:570px}.finance-scroll th{font-family:var(--mono);font-weight:500;font-size:10px}.finance-scroll tbody tr:nth-child(even){background:#f0f3ef}.age-fill{background:#087e78}.age-track,.age-fill{border-radius:1px}.age-callout strong{color:#164e63;font-family:var(--serif)}#datos-abiertos ul{columns:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;list-style:none;padding:0;border-top:1px solid var(--line);border-left:1px solid var(--line)}#datos-abiertos li{margin:0;padding:14px 16px;border-bottom:1px solid var(--line);border-right:1px solid var(--line)}#datos-abiertos li a{display:block;text-decoration:none;font-weight:600;font-size:13px}#datos-abiertos li a:before{content:"↓ ";color:#087e78}#datos-abiertos li:after{content:"DATOS ABIERTOS";display:block;font-family:var(--mono);font-size:9px;letter-spacing:.07em;color:var(--muted);margin-top:5px}.footer-note{font-size:12px;line-height:1.6}main>footer{border-top:1px solid #b9c5c6;padding:14px 0}.editorial-sources{font-size:12px;color:var(--muted);line-height:1.6;margin:14px 0 30px}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #087e78;outline-offset:3px}button:disabled{opacity:.5}
@media(max-width:1050px){.workspace{grid-template-columns:1fr}.toolbar-group{grid-template-columns:repeat(3,minmax(0,1fr))}.hero-inner{gap:24px}.hero-stat{padding-left:20px}.ranking{max-height:510px}.kpis{grid-template-columns:repeat(4,minmax(0,1fr))}.kpis .card{padding:14px}.card .value,.lead-kpis .card .value{font-size:29px}}
@media(max-width:720px){html{scroll-padding-top:65px}main{padding:0 16px 32px}.ts-native-header{padding:12px 16px;gap:10px}.ts-native-header nav{gap:12px}.ts-native-header nav a{font-size:11px}.hero{padding:25px 20px 24px}.hero-inner{display:block}.hero h1{font-size:clamp(34px,9vw,48px)}.hero p{font-size:13px;line-height:1.55}.hero-stat{display:flex;align-items:center;gap:12px;padding:12px 0 0;margin-top:18px;border-left:0;border-top:1px solid #607985}.hero-stat strong{font-size:44px}.hero-stat span{font-size:12px}.hero-stat small{margin:0 0 0 auto;font-size:9px;text-align:right}.hero-actions-editorial{gap:8px;margin-top:16px}.hero-actions-editorial a{font-size:12px;padding:8px 9px}.dashboard-nav{padding:8px 0;margin-bottom:16px}.dashboard-nav a{padding:7px 9px;font-size:11px}.section-heading{align-items:start;margin:27px 0 12px;padding-top:13px;gap:8px}.section-heading h2,.detail h2{font-size:28px}.section-heading>p{font-size:12px}.kpis,.lead-kpis{grid-template-columns:repeat(2,minmax(0,1fr));margin-bottom:20px}.kpis .card,.lead-kpis .card{padding:14px 10px;border-bottom:1px solid var(--line)}.kpis .card:nth-child(2n){border-right:0}.card .value,.lead-kpis .card .value{font-size:clamp(22px,6.5vw,30px);white-space:normal}.card .label{font-size:9px}.card .note{font-size:11px}.editorial-section{margin:23px 0}.editorial-section>header{display:block}.editorial-section>header h2{font-size:27px}.editorial-section>header span{display:block;margin-top:5px}.insight-strip{grid-template-columns:1fr}.insight-strip article{padding:16px;border-right:0;border-bottom:1px solid var(--line)}.insight-strip article:last-child{border-bottom:0}.insight-strip h3{font-size:21px;margin:6px 0}.insight-number{font-size:34px;margin:5px 0}.insight-strip p{font-size:12px}.trend-grid{grid-template-columns:1fr;gap:14px}.panel-header{padding:14px}.panel-header h2,.panel-header h3{font-size:22px}.trend-chart{padding:9px 6px}.trend-chart svg text{font-size:15px}.trend-note{padding:0 14px}.trend-link{margin-left:14px}.toolbar{padding:12px}.toolbar-group{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.toolbar label{font-size:11px}.toolbar select,.toolbar input{font-size:12px;padding:8px 5px}.toolbar-group>div:first-child{grid-column:1/-1}.quick-actions{gap:6px}.quick-actions button{padding:8px 10px;font-size:12px}.workspace{gap:14px}.workspace .panel-header{min-height:0}.map-views button{min-height:40px}.ranking{padding:0 12px 12px}#map{height:510px!important;max-height:510px!important;min-height:0}.legend{max-width:170px;font-size:10px}.detail{padding:16px;margin:22px 0}.detail-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.detail-item{padding:12px 9px}.detail-item strong{font-size:21px}#territorial-comparison .toolbar-group{grid-template-columns:1fr}#territorial-comparison #comparison-result{grid-template-columns:repeat(2,minmax(0,1fr))}#territorial-comparison .quick-actions{display:grid;grid-template-columns:1fr 1fr}#territorial-comparison #compare-current{grid-column:1/-1}#datos-abiertos ul{grid-template-columns:repeat(2,minmax(0,1fr))}#datos-abiertos li{padding:12px 9px}#datos-abiertos li a{font-size:12px}.age-layout{padding:14px}}
.chart-data{margin:12px 3px 0;border-top:1px solid var(--line);font-size:12px;color:var(--accent)}.chart-data summary{cursor:pointer;padding:10px 0;font-weight:600}.chart-data-scroll{max-height:240px;overflow:auto}.chart-data table{font-variant-numeric:tabular-nums}.chart-data th{position:sticky;top:0;background:var(--surface)}.trend-chart svg text{font-size:11px}.trend-chart svg .chart-grid .tick line{stroke:#dfe5e3}.insight-number{font-size:clamp(27px,3vw,40px)}.hero{padding-top:32px;padding-bottom:30px}.hero h1{font-size:clamp(38px,4vw,60px)}.dashboard-nav{margin-bottom:18px}.dashboard-nav+#panorama>.section-heading{margin-top:20px}.hero-stat small{font-size:11px}.editorial-sources{margin-bottom:18px}.toolbar .export-control{grid-column:auto}#datos-abiertos li:after{content:none}#datos-abiertos li .dataset-meta{display:block;font:10px var(--mono);color:var(--muted);margin-top:5px}
@media(max-width:720px){.hero{padding-top:24px;padding-bottom:22px}.hero h1{font-size:clamp(33px,8.9vw,45px)}.trend-chart svg text{font-size:11px}.toolbar .export-control{grid-column:1/-1}.hero-stat small{font-size:9px}.dashboard-nav{mask-image:linear-gradient(to right,#000 95%,transparent)}}
.map-scale-control{display:flex;gap:8px;align-items:center;margin-top:12px}.map-scale-control label{margin:0;font:500 10px var(--mono);text-transform:uppercase}.map-scale-control select{min-width:0;min-height:34px;padding:6px 9px;font-size:12px}.legend{max-width:230px}.legend-row{align-items:flex-start}.legend-swatch{flex-shrink:0;margin-top:3px}.comparison-visual{margin:22px 0;padding:18px 20px;background:#f3f6f2;border-top:1px solid #b4c6c3;border-bottom:1px solid #b4c6c3}.comparison-visual h3{font-family:var(--serif);font-size:23px;font-weight:550;margin:0}.comparison-visual>p{margin:6px 0 16px}.compare-plot-row{display:grid;grid-template-columns:minmax(90px,150px) minmax(0,1fr) 115px;gap:14px;align-items:center;margin:12px 0}.compare-plot-row>span{font-size:13px;font-weight:600}.compare-plot-row strong{font-size:15px;font-variant-numeric:tabular-nums;text-align:right;color:#164e63}.compare-plot-track{height:22px;background:#e0e7e4;position:relative}.compare-plot-bar{position:absolute;top:3px;bottom:3px}.compare-plot-ref{position:absolute;top:-4px;bottom:-4px;border-left:2px dashed #101d30;z-index:1}.comparison-visual .compare-plot-key{font-size:11px!important;margin-bottom:0}.comparison-visual:empty{display:none}@media(max-width:720px){.map-scale-control{flex-wrap:wrap}.legend{max-width:177px}.comparison-visual{padding:14px 10px}.comparison-visual h3{font-size:21px}.compare-plot-row{grid-template-columns:minmax(70px,90px) minmax(0,1fr) minmax(64px,78px);gap:7px}.compare-plot-row>span,.compare-plot-row strong{font-size:11px}.compare-plot-track{height:19px}}
.gap-editorial{display:grid;grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);gap:32px;padding:24px 26px;margin:22px 0 28px;background:#e8efec;border-top:2px solid #164e63;border-bottom:1px solid #b9c9c5}.gap-context .eyebrow{font:500 10px var(--mono);color:#08746f}.gap-context h3{font:550 clamp(22px,2.4vw,32px)/1.2 var(--serif);margin:8px 0;color:#101d30}.gap-number{font-size:clamp(40px,5vw,65px);font-weight:650;line-height:1.05;letter-spacing:-.055em;color:#164e63;font-variant-numeric:tabular-nums}.gap-number span{font-size:.48em;letter-spacing:0}.gap-context p:last-child{font-size:12px;color:#536273;line-height:1.55;margin:10px 0 0}.gap-chart{align-self:center;min-width:0}.gap-chart>p{font-size:13px;font-weight:600;margin:0 0 14px}.gap-row{display:grid;grid-template-columns:66px minmax(0,1fr) 78px;gap:10px;align-items:center;margin:14px 0}.gap-row>span,.gap-row strong{font-size:13px;font-weight:600}.gap-row strong{text-align:right;font-variant-numeric:tabular-nums}.gap-track{height:24px;background:#d0ded9}.gap-track>span{display:block;height:100%;background:#087e78}.gap-row:nth-of-type(2) .gap-track>span{background:#49738c}.gap-axis{display:flex;justify-content:space-between;margin:0 88px 16px 76px;font:10px var(--mono);color:#536273}.gap-chart>a{font-size:12px;font-weight:600}.dashboard-nav a:focus-visible{outline-offset:-2px}.dashboard-nav{mask-image:none}.dashboard-nav a{min-height:40px;display:inline-flex;align-items:center}.ranking table thead th:first-child{width:42px}
@media(max-width:720px){.gap-editorial{grid-template-columns:1fr;gap:16px;padding:16px;margin:18px 0 22px}.gap-row{grid-template-columns:55px minmax(0,1fr) 65px;gap:8px}.gap-axis{margin-left:63px;margin-right:73px}.gap-row strong,.gap-row>span{font-size:12px}.gap-track{height:22px}.dashboard-nav a{min-height:44px}.dashboard-nav{scrollbar-width:auto}}
.mobile-section-index{display:none}
@media(max-width:720px){.dashboard-nav{display:none}.mobile-section-index{display:block;position:sticky;top:0;z-index:1000;background:var(--surface);border-bottom:1px solid #b9c9c5;margin:0 0 16px}.mobile-section-index summary{display:flex;align-items:center;justify-content:space-between;gap:10px;min-height:48px;padding:10px 12px;cursor:pointer;font-size:13px;font-weight:600;color:#164e63;list-style:none}.mobile-section-index summary::-webkit-details-marker{display:none}.mobile-section-index summary:after{content:"+";font-size:20px;line-height:1}.mobile-section-index[open] summary:after{content:"−"}.mobile-section-index summary span{margin-left:auto;font:10px var(--mono);color:var(--muted)}.mobile-section-index nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));padding:0 8px 10px;gap:4px;border-top:1px solid var(--line)}.mobile-section-index nav a{min-height:44px;padding:10px 7px;display:flex;align-items:center;text-decoration:none;font-size:12px;font-weight:600;line-height:1.3;color:#164e63}.mobile-section-index nav a:hover{background:var(--accent-soft)}.mobile-section-index summary:focus-visible{outline:3px solid #087e78;outline-offset:-3px}.finance-scroll{overflow:visible}.finance-scroll table,#inteligencia-territorial .finance-scroll table{min-width:0;width:100%;display:block}.finance-scroll table caption{display:block;text-align:left;font-size:12px;margin:8px 0}.finance-scroll thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}.finance-scroll tbody{display:block}.finance-scroll tbody tr{display:grid;grid-template-columns:1fr 1fr;gap:0 12px;border-bottom:1px solid var(--line);padding:12px 6px}.finance-scroll tbody td{display:block;min-width:0;padding:8px 0;border:0;text-align:left;white-space:normal;overflow-wrap:anywhere}.finance-scroll tbody td:first-child{grid-column:1/-1;font-weight:650;font-size:15px;border-bottom:1px solid var(--line)}.finance-scroll tbody td:before{content:attr(data-column);display:block;font-size:10px;color:var(--muted);font-weight:500;line-height:1.4;margin-bottom:3px}.finance-scroll tbody td[colspan]{grid-column:1/-1}.finance-scroll tbody td a{overflow-wrap:anywhere}}
.compare-history{margin-top:26px;padding-top:20px;border-top:1px solid #b4c6c3}.compare-history svg{display:block;width:100%;max-width:850px;height:auto;margin:12px auto 0;font-family:var(--sans);font-size:11px;overflow:visible}.history-legend{display:flex;flex-wrap:wrap;gap:10px 20px;margin:12px 0}.history-legend span{display:inline-flex;align-items:center;gap:7px;font-size:12px;font-weight:600}.history-legend i{display:inline-block;width:22px}.compare-history .chart-data table{min-width:400px}.compare-history .chart-data-scroll{overflow:auto}.compare-history>p{max-width:820px}
@media(max-width:720px){.compare-history{margin-top:18px;padding-top:15px}.history-legend{gap:8px 12px}.history-legend span{font-size:11px}.compare-history svg{font-size:11px}.compare-history .chart-data table{min-width:370px}}
.chart-export-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:12px 3px 0}.chart-export-actions button{border:1px solid #b6c5c5;background:#fffefa;color:#164e63;font:600 12px var(--sans);padding:8px 12px;min-height:38px;border-radius:2px;cursor:pointer}.chart-export-actions button:hover{background:#e4efed}.chart-export-actions span{font-size:12px;color:#a8432b}@media(max-width:720px){.chart-export-actions button{min-height:44px;flex:1}.chart-export-actions span:empty{display:none}}
.scatter-callout{margin:0 20px 10px;padding:12px 15px;border-left:3px solid #a8432b;background:#f4e7df}.scatter-callout strong{font-size:27px;line-height:1.1;font-weight:650;letter-spacing:-.035em;color:#803824}.scatter-callout p{font-size:12px;line-height:1.5;margin:6px 0 0;color:#473c35}.scatter-examples{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 20px 12px;border-top:1px solid var(--line);padding-top:12px}.scatter-examples dt{font:500 10px var(--mono);text-transform:uppercase;color:#536273}.scatter-examples dd{font-size:12px;font-weight:600;margin:4px 0 0;color:#164e63}.history-metric{font-weight:600;color:#164e63}.history-csv{border:1px solid #b6c5c5;background:#fffefa;color:#164e63;min-height:44px;padding:8px 12px;font-weight:600;margin-top:10px;border-radius:2px;cursor:pointer}.history-csv:hover{background:#e4efed}
@media(max-width:720px){.scatter-callout{margin:0 12px 10px}.scatter-examples{margin:0 12px 12px}.scatter-callout strong{font-size:24px}.scatter-examples dt{font-size:9px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important}}
''')
    write(css, read(css)+read(Path(__file__).with_name('dark_signal_connectivity.css')))
    generated=read(dest/"index.html")
    generated=generated.replace("</head>", '<link rel="stylesheet" href="../assets/fonts.css"><script src="../assets/native-nav.js" defer></script></head>',1)
    write(dest/"index.html", generated)
    # Hash the final branded stylesheet, including the TechScope-specific CSS.
    css_version = hashlib.sha256(css.read_bytes()).hexdigest()[:12]
    final_html = read(dest/"index.html")
    final_html = re.sub(r'(assets/dashboard\.css\?v=)[0-9a-f]+', lambda match: match.group(1)+css_version, final_html)
    write(dest/"index.html", final_html)
    # Publication gate: verify the exact generated HTML and every declared file.
    for item in manifest["files"]+[manifest["geometry_transport"]]:
        resource=dest/item["path"]
        if not resource.is_file() or resource.stat().st_size!=item["bytes"] or hashlib.sha256(resource.read_bytes()).hexdigest()!=item["sha256"]:
            raise RuntimeError("Connectivity publication integrity failure: "+item["path"])
    for marker in ('id="hallazgos-editoriales"', 'id="gap-editorial-title"', 'id="inteligencia-territorial"', 'id="atlas-integrado"', 'id="datos-abiertos"'):
        if final_html.count(marker)!=1:
            raise RuntimeError("Missing or duplicated editorial section: "+marker)
    for marker in ("lead-5g","lead-share","lead-speed","lead-latency"):
        match=re.search(r'id="'+marker+r'"[^>]*>([^<]*)<',final_html)
        if not match or match.group(1).strip() in ("","—"):
            raise RuntimeError("Missing pre-rendered headline metric: "+marker)
    print(f"Connectivity integrity gate: {len(manifest['files'])} resources and editorial sections verified")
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
        if "conectividad/" in n: continue
        amended = re.sub(r'(<a\b[^>]*>Estadísticas y Atlas</a>)', r'\1'+link, n, count=1)
        if n != amended:
            write(p, h[:nav.start()]+amended+h[nav.end():])
            updated += 1
    home_nav = re.search(r'<nav\b[^>]*id="main-nav"[^>]*>[\s\S]*?</nav>', read(site/"index.html"))
    if not updated and not (home_nav and re.search(r'href="(?:\./|'+re.escape(BASE)+r')?'+re.escape(ROUTE)+r'"', home_nav.group())):
        raise RuntimeError("No TechScope navigation entry was installed")
    home = site/"index.html"
    h = read(home)
    if 'id="connectivity-spotlight"' not in h:
        anchor = '<div class="hero-actions">'
        if anchor not in h:
            raise RuntimeError("Missing home navigation anchor")
        h = h.replace('</figure></section>', '</figure></section><a id="connectivity-spotlight" class="ds-connectivity-link" href="'+BASE+ROUTE+'">Observatorio de conectividad y 5G →</a>',1)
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
    elif new not in nav_js and ('id="connectivity-spotlight"' not in read(home) or 'actions.innerHTML=' in nav_js):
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
