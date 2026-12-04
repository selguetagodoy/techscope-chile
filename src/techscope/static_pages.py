"""Static pages for indexable views and permanent documentary citations."""
from hashlib import sha256
from html import escape, unescape
from pathlib import Path
import re
from .storage import SITE, atomic_json, atomic_text

BASE="https://selguetagodoy.github.io/techscope-chile/"
VIEWS={"radar":"radar","datos":"datos","licitaciones":"licitaciones","reportes":"reportes","fuentes":"fuentes","buscar":"buscar"}

def e(v): return escape(str(v or ""),quote=True)
def slug(record): return sha256(str(record.get("id","")).encode()).hexdigest()[:24]

def date_label(r):
    value = r.get("published_at")
    if value:
        return "Publicado: " + readable_date(value)
    seen = r.get("first_seen_at")
    return "Sin fecha de publicación" + (" · detectado: " + readable_date(seen) if seen else "")


def readable_date(value):
    from datetime import datetime
    raw = str(value or "")
    if re.fullmatch(r"\d{4}-\d{2}", raw):
        month = int(raw[5:7])
        months = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
        return f"{months[month - 1]} {raw[:4]}" if 1 <= month <= 12 else raw
    try:
        date = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if date.tzinfo is not None:
            from zoneinfo import ZoneInfo
            date=date.astimezone(ZoneInfo("America/Santiago"))
        label=f"{date.day} {('ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic')[date.month - 1]} {date.year}"
        return f"{label}, {date:%H:%M} h de Chile" if re.search(r"[T ]\d{2}:\d{2}",raw) else label
    except ValueError:
        return raw

def title_key(value):
    text=unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\W+", " ", text.casefold()).strip()


def editorial_title(record, overrides=None):
    explicit = (overrides or {}).get(str(record.get("id") or "")) or (overrides or {}).get(str(record.get("url") or ""))
    if explicit:
        return str(explicit)
    raw = unescape(re.sub(r"<[^>]+>", " ", str(record.get("title") or "Documento sin título"))).strip()
    raw = re.sub(r"^extracto de notificación\s*[:–—-]?\s*", "", raw, flags=re.I)
    letters = [char for char in raw if char.isalpha()]
    if len(letters) >= 12 and sum(char.isupper() for char in letters) / len(letters) >= .78:
        raw = raw.lower()
        raw = raw[0].upper() + raw[1:]
        for acronym in ("N°", "NCG", "CMF", "FNE", "TDLC", "SUBTEL", "ISP", "ANCI", "S.A.", "SpA"):
            raw = re.sub(rf"\b{re.escape(acronym.casefold())}\b", acronym, raw, flags=re.I)
    return raw


def card(r, overrides=None):
    badge='<p class="editorial-badge">Destacado editorial</p>' if r.get("editorial_status")=="reviewed" else ""
    href=r.get("url") if r.get("regulatory_item") else f"registro/{slug(r)}/"
    external=' target="_blank" rel="noopener noreferrer"' if r.get("regulatory_item") else ""
    label = editorial_title(r, overrides)
    official = f'<small class="official-title">Título de la fuente: {e(r.get("title"))}</small>' if label != r.get("title") else ""
    summary = f'<p>{e(str(r.get("summary") or "")[:240])}</p>' if r.get("summary") else ""
    return f'<article class="weekly-card"><div class="weekly-meta">{e(date_label(r))} · {e(r.get("organization"))}</div><a href="{e(href)}"{external}>{e(label)}</a>{official}{summary}{badge}</article>'

def report_cards(rows):
    """Render a useful first view even before client-side report hydration."""
    rows = sorted(rows or [], key=lambda row: str(row.get("generated_at") or ""), reverse=True)
    selected = []
    for kind in ("daily", "weekly", "monthly"):
        row = next((item for item in rows if item.get("kind") == kind), None)
        if row:
            selected.append(row)
    if not selected:
        return '<p class="empty-state">No hay novedades verificadas en este corte. El RSS incluye únicamente cortes diarios con novedades confirmadas.</p>'
    labels = {"daily": "Diario", "weekly": "Semanal", "monthly": "Mensual"}
    cards = []
    for row in selected:
        kind = row.get("kind")
        try:
            count = int(row.get("item_count") or 0)
        except (TypeError, ValueError):
            count = 0
        partial = "parcial" in str(row.get("coverage") or "").casefold()
        coverage = "Cobertura parcial" if partial else "Cobertura reportada"
        if kind == "daily" and count == 0:
            summary = "Sin novedades verificadas en la ventana de 24 horas. " + coverage + "."
        else:
            noun = "novedad" if count == 1 else "novedades"
            summary = f"{count} {noun} verificadas · {coverage.lower()}."
        formats = (("pdf_url", "PDF"), ("html_url", "HTML"), ("csv_url", "CSV"),
                   ("text_url", "Texto"), ("markdown_url", "Markdown"))
        links = "".join(
            f'<a class="report-format{" primary" if key == "pdf_url" else ""}" href="{e(row.get(key))}">{label}</a>'
            for key, label in formats if row.get(key)
        )
        cards.append(
            '<article class="report-card report-edition report-featured">'
            f'<div class="report-edition-meta"><span>{e(labels.get(kind, "Reporte"))}</span>'
            f'<time>{e(readable_date(row.get("generated_at")))}</time></div>'
            f'<h3>{e(row.get("title") or "Reporte regulatorio")}</h3>'
            f'<p>{e(summary)}</p><div class="report-links">{links}</div></article>'
        )
    return '<section class="report-lead"><h2>Últimos reportes publicados</h2><div class="report-lead-grid">' + "".join(cards) + '</div></section>'

def replace_block(text,id,content):
    pattern=rf'(<div id="{id}"[^>]*>).*?(</div>\s*<!-- static:{id} -->)'
    if re.search(pattern,text,re.S): return re.sub(pattern,lambda m:m[1]+content+m[2],text,count=1,flags=re.S)
    pattern=rf'(<div id="{id}"[^>]*>).*?(</div>)'
    return re.sub(pattern,lambda m:m[1]+content+m[2]+f'<!-- static:{id} -->',text,count=1,flags=re.S)

def catalog_rows(items):
    return "".join(
        f'<tr><td><a href="{e(s.get("url"))}" target="_blank" rel="noopener noreferrer">{e(s.get("name"))} ↗</a><small>{e(s.get("category"))}</small></td>'
        f'<td><span class="semantic-status">{e(s.get("integration_status") or "Manual")}</span></td></tr>'
        for s in items
    )

ROUTE_HEADING_IDS={"radar":"items-title","datos":"inclusion-title","licitaciones":"purchases-title","reportes":"report-title","fuentes":"coverage-title"}
def route_heading(page,view):
    """Give each static view a meaningful H1 for readers and search engines."""
    page=re.sub(r'<h1([^>]*)>(.*?)</h1>',r'<h2\1>\2</h2>',page,count=1,flags=re.S)
    if view=="buscar":
        return re.sub(r'<h2(\s*)>Buscar en TechScope</h2>',r'<h1 class="route-page-title">Buscar en TechScope</h1>',page,count=1)
    if view in ROUTE_HEADING_IDS:
        pattern=r'<h2(\s+id="'+ROUTE_HEADING_IDS[view]+r'"[^>]*)>(.*?)</h2>'
        page=re.sub(pattern,r'<h1\1 class="route-page-title">\2</h1>',page,count=1,flags=re.S)
        if view=="datos":
            page=re.sub(r'(<h1\b[^>]*id="inclusion-title"[^>]*>)(.*?)(</h1>)',r'\1Inclusión y desconexión digital en Chile\3',page,count=1,flags=re.S)
        return page
    return page

def prune_view_sections(page, view):
    """Keep only sections for the requested route; shared header and footer stay in place."""
    tokens=list(re.finditer(r'</?section\b[^>]*>',page,re.I))
    depth=0; root_start=0; root_keep=False; remove=[]
    for token in tokens:
        tag=token.group(0)
        if tag.startswith('</'):
            depth-=1
            if depth==0 and not root_keep:
                remove.append((root_start,token.end()))
        else:
            if depth==0:
                root_start=token.start()
                match=re.search(r'\bdata-view="([^"]+)"',tag)
                root_keep=bool(match and match.group(1)==view)
            depth+=1
    for start,end in reversed(remove):
        page=page[:start]+page[end:]
    return page


def build_pages(records, weekly, status, stats):
    template=(SITE.parent/"src/techscope/templates/index.html").read_text(encoding="utf8")
    template=re.sub(r'<aside class="hero-aside executive-metrics"[^>]*>.*?</aside>', "", template, count=1, flags=re.S)
    template=template.replace("Observatorios regulatorios prioritarios","Áreas de seguimiento regulatorio")
    template=template.replace("Ver catastro de fuentes públicas y clasificación A / B / C (incluye fuentes no automatizadas)","Fuentes públicas y estado de cobertura")
    template=template.replace("Organismo, API, formato…","Organismo o materia")
    template=template.replace("Automatización<select","Estado de cobertura<select")
    template=template.replace('<option value="A">A · inmediata</option><option value="B">B · extracción adicional</option><option value="C">C · futura</option>',
                              '<option value="Activa">Activa</option><option value="Parcial">Parcial</option><option value="Manual">Manual</option>')
    template=re.sub(r'(<table class="data-table source-catalog-table"><thead><tr>).*?(</tr></thead>)',
                    r'\1<th>Fuente</th><th>Estado de cobertura</th>\2',template,count=1,flags=re.S)
    from .storage import read_json
    title_overrides = read_json(SITE.parent / "data/curated/editorial_titles.json", {})
    home_editorial = read_json(SITE.parent / "data/curated/home_editorial.json", {})
    map_config = read_json(SITE.parent / "config/map.json", {})
    map_attribution=e(map_config.get("attribution") or "Cartografía referencial")
    map_note=e(map_config.get("note") or "Límites referenciales para visualización.")
    template=re.sub(r'Cartografía de referencia DPA 2020, servicio MINVU\.',f'Cartografía: {map_attribution}. {map_note}',template,count=1)
    template=re.sub(r'(<tbody id="source-catalog-list">).*?(</tbody>)',r'\1\2',template,count=1,flags=re.S)
    records=sorted(records,key=lambda r:str(r.get("published_at") or ""),reverse=True)
    official=[r for r in records if r.get("source_id")!="pisapapeles-rss" and not str(r.get("source_id") or "").startswith(("press-", "guild-")) and r.get("record_type")!="evento"]
    featured={r["id"] for r in weekly[:8]}
    recent=[r for r in official if r.get("published_at") and r["id"] not in featured][:3]
    from datetime import datetime, timezone, timedelta
    from .editorial import publication_time
    now=datetime.now(timezone.utc); recent_count=sum(1 for r in official if (t:=publication_time(r)) and now-timedelta(days=7)<=t<=now)
    cut=status.get("generated_at")
    from zoneinfo import ZoneInfo
    local_cut=datetime.fromisoformat(cut.replace("Z","+00:00")).astimezone(ZoneInfo("America/Santiago")) if cut else None
    template=re.sub(r'<aside[^>]*id="executive-metrics"[^>]*>.*?</aside>', '<aside class="hero-aside executive-metrics" id="executive-metrics" hidden></aside>', template, count=1, flags=re.S)
    template=replace_block(template,"radar-preview","".join(card(row,title_overrides) for row in recent))
    homepage_weekly=weekly
    template=replace_block(template,"weekly-list","".join(card(row,title_overrides) for row in homepage_weekly[:3]) or '<p class="empty-state">No hay destacados nuevos esta semana. Consulta el Boletín Oficial y el radar documental.</p>')
    def compact_home_record(row):
        return {"id": row.get("id"), "title": editorial_title(row, title_overrides),
                "official_title": row.get("title"), "summary": str(row.get("summary") or "")[:260],
                "url": row.get("url"), "detail_url": row.get("detail_url"),
                "organization": row.get("organization"), "published_at": row.get("published_at"),
                "record_type": row.get("record_type"), "source_id": row.get("source_id"), "editorial_status":row.get("editorial_status")}
    from datetime import date
    today = datetime.now(ZoneInfo("America/Santiago")).date().isoformat()
    deadline_rows = read_json(SITE / "data/deadlines.json", {}).get("items", [])
    deadline_rows = sorted((row for row in deadline_rows if str(row.get("closing_date") or "") >= today), key=lambda row: row.get("closing_date") or "")[:4]
    source_rows = status.get("sources", [])
    enabled_count = sum(1 for row in source_rows if row.get("status") == "ok")
    home_doc = {
        "schema": 1,
        "generated_at": cut,
        "headline": "¿Qué cambió hoy?",
        "dek": "Normas, dictámenes, consultas y publicaciones recientes, con fecha, organismo y fuente original.",
        "editorial_headline": home_editorial.get("headline", ""),
        "keys": [compact_home_record(row) for row in homepage_weekly[:3]],
        "deadlines": [{"title": row.get("title"), "organization": row.get("organization"),
                       "closing_date": row.get("closing_date"), "url": row.get("url"),
                       "kind": row.get("kind"), "evidence": str(row.get("evidence") or "")[:180]}
                      for row in deadline_rows],
        "source_health": {"state": "ok" if source_rows and enabled_count == len(source_rows) else "partial",
                          "generated_at": cut, "available": enabled_count, "total": len(source_rows)},
    }
    atomic_json(SITE / "data/home.json", home_doc)
    template=replace_block(template,"record-list","".join(card(row,title_overrides) for row in official[:25]))
    from .editorial_home import display_title
    key_cards=[]
    for index,row in enumerate(home_doc["keys"]):
        meta=" · ".join(x for x in ("Prensa atribuida" if row.get("editorial_status")=="attributed_media" else "",readable_date(row.get("published_at")), row.get("organization")) if x)
        href=row.get("detail_url") or row.get("url") or "radar/"
        analysis=home_editorial.get("keys",{}).get(row.get("id"))
        summary=analysis or row.get("summary") or "Consulta el documento original y su contexto en el radar."
        featured_class=" home-key-lead" if index==0 else ""
        analysis_label='<span class="home-analysis-label">LECTURA</span> ' if analysis else ''
        official_title=row.get("official_title")
        official_markup=('<small class="official-title">Título de la fuente: '+e(official_title)+'</small>') if official_title and official_title!=row.get("title") else ""
        key_cards.append(f'<article class="home-key{featured_class}"><p class="weekly-meta">{e(meta)}</p><h3><a href="{e(href)}">{e(display_title(row.get("title")))}</a></h3>{official_markup}<p class="home-analysis">{analysis_label}{e(summary)}</p><a class="home-key-source" href="{e(row.get("url") or href)}">Fuente y ficha ↗</a></article>')
    from datetime import date as date_type
    def deadline_row(row):
        try:days=(date_type.fromisoformat(str(row.get("closing_date")))-date_type.fromisoformat(today)).days
        except ValueError:days=99
        urgent=' class="deadline-urgent"' if 0<=days<7 else ""
        return f'<li><time{urgent} datetime="{e(row.get("closing_date"))}">{e(readable_date(row.get("closing_date")))}</time><a href="{e(row.get("url") or "calendario/")}">{e(row.get("title"))}</a><span>{e(row.get("organization"))}</span></li>'
    deadlines_markup="".join(deadline_row(row) for row in home_doc["deadlines"][:3]) or '<li class="empty-state">No hay cierres próximos confirmados en las fuentes cargadas.</li>'
    keys_markup = "".join(key_cards) or '<p class="empty-state">No hay novedades confirmadas en este corte.</p>'
    brief=(f'<section id="homepage-brief" class="home-brief section" data-view="resumen" aria-labelledby="brief-title">'
           f'<div class="home-brief-heading"><div><p class="eyebrow">LECTURA EDITORIAL · {e(readable_date(cut) if cut else "Corte disponible")}</p><h2 id="brief-title">Claves de la semana</h2></div><a href="reportes/">Ver reportes →</a></div>'
           f'<div class="home-key-grid">{keys_markup}</div>'
           f'<div class="home-deadlines"><div><p class="eyebrow">AGENDA</p><h2>Próximos plazos</h2><p>Fechas y trámites con respaldo en la fuente oficial.</p></div><ul>{deadlines_markup}</ul><a href="calendario/">Abrir calendario →</a></div></section>')
    hero=re.search(r'<section class="hero"[^>]*>.*?</section>',template,re.S)
    if hero:
        template=template[:hero.end()]+brief+template[hero.end():]
    for pattern in (
        r'<section id="home-official-bulletin"[^>]*>.*?</section>',
        r'<section id="destacados"[^>]*>.*?</section>',
        r'<section id="home-public-voices"[^>]*>.*?</section>',
        r'<section data-view="resumen" class="section">.*?<div id="radar-preview".*?</section>',
    ):
        template=re.sub(pattern,"",template,count=1,flags=re.S)
    template=re.sub(r'<div class="regulatory-shortcuts home-shortcuts">.*?</div>', '', template, count=1, flags=re.S)
    template=re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="TechScope Chile explica la agenda digital con evidencia: regulación, telecomunicaciones, ciberseguridad, datos y economía digital.">',template,count=1)
    template=re.sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="TechScope Chile · Inteligencia regulatoria digital">',template,count=1)
    template=re.sub(r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="Qué cambió, qué se discute y cuáles son los próximos hitos regulatorios de Chile.">',template,count=1)
    template=re.sub(r'<h1 id="hero-title">.*?</h1>', '<h1 id="hero-title">Entiende el cambio.<br><span class="ds-hero-accent">Anticipa lo que viene.</span></h1>', template, count=1, flags=re.S)
    template=re.sub(r'<p class="hero-copy">.*?</p>', '<p class="hero-copy">Regulación, tecnología e infraestructura digital en Chile.</p>', template, count=1, flags=re.S)
    template=re.sub(r'<div class="hero-actions"><a class="button" href="radar/">Explorar radar →</a><a class="quiet-button" href="datos/">Datos abiertos →</a></div>', '<div class="hero-actions"><a class="button" href="radar/">Explorar radar</a><a class="quiet-button" href="datos/">Datos abiertos</a><a class="quiet-button" href="#observatorios">Explorar observatorios</a></div>', template, count=1, flags=re.S)
    if 'property="og:image"' not in template:
        template=template.replace('</head>','<meta property="og:image" content="'+BASE+'assets/og/home.png"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="TechScope Chile · Inteligencia regulatoria digital"><meta name="twitter:description" content="Qué cambió, qué se discute y cuáles son los próximos hitos regulatorios de Chile."><meta name="twitter:image" content="'+BASE+'assets/og/home.png"></head>',1)
    template=re.sub(r'<a class="source-link" id="header-update"[^>]*>.*?</a>', '<a class="source-link" id="header-update" href="fuentes/" aria-label="Estado de las fuentes: consultar metodología"><span class="coverage-dot" aria-hidden="true"></span><span>Fuentes</span></a>',template,count=1)
    atomic_text(SITE/"index.html",template)
    for path,view in VIEWS.items():
        page=template.replace("<head>","<head><base href=\x22../\x22>")
        page=page.replace("<body>","<body data-default-view=\x22"+view+"\x22>")
        page=re.sub(r'<section([^>]*data-view="([^"]+)"[^>]*)>',lambda m:'<section'+re.sub(r'\s+hidden\b','',m[1])+(' hidden' if m[2]!=view else '')+'>',page)
        page=route_heading(page,view)
        route_titles={"radar":"Radar regulatorio y novedades | TechScope Chile","datos":"Inclusión y desconexión digital en Chile | TechScope Chile","licitaciones":"Compras públicas y licitaciones | TechScope Chile","reportes":"Reportes de inteligencia regulatoria | TechScope Chile","fuentes":"Fuentes y cobertura | TechScope Chile","buscar":"Buscar en TechScope Chile"}
        page=re.sub(r"<title>.*?</title>",f"<title>{route_titles.get(view, 'TechScope Chile')}</title>",page,count=1,flags=re.S)
        page=prune_view_sections(page,view)
        if view == "reportes":
            reports = read_json(SITE / "reportes/index.json", [])
            markup = report_cards(reports)
            empty_report_list = '<div id="report-list" class="report-list"><p class="empty-state">Aún no hay reportes generados.</p></div>'
            page = page.replace(empty_report_list, '<div id="report-list" class="report-list">' + markup + '</div>', 1)
        atomic_text(SITE/path/"index.html",page)


    about = '''<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Acerca de TechScope Chile</title><meta name="description" content="Propósito, método y contacto de TechScope Chile, observatorio independiente de regulación digital en Chile."><link rel="canonical" href="''' + BASE + '''acerca/"><link rel="stylesheet" href="../assets/styles.css?v=20261130-audit4"><link rel="stylesheet" href="../assets/fonts.css"></head><body><main id="main" class="wrap sector-main"><section class="section"><p class="eyebrow">PROYECTO</p><h1>Acerca de TechScope Chile</h1><p>Observatorio independiente de regulación, tecnología y economía digital en Chile. Organiza información pública con trazabilidad hacia documentos y fuentes originales.</p><h2>Fuentes y metodología</h2><p>Las fichas distinguen normas, dictámenes, proyectos, consultas, compras públicas y publicaciones de prensa. Las fechas y estados se vinculan con su fuente; la herramienta no sustituye la revisión del documento oficial ni determina su vigencia jurídica.</p><p>El sistema combina publicaciones institucionales, boletines oficiales, expedientes legislativos y fuentes sectoriales. La cobertura es selectiva y puede ser parcial; cada ficha enlaza el material original disponible.</p><section class="creator-profile" aria-labelledby="creator-heading"><p class="eyebrow">CREADOR Y DESARROLLADOR</p><h2 id="creator-heading">Sebastián Elgueta Godoy</h2><p class="creator-role">Sociólogo · Políticas públicas, asuntos públicos y transformación digital</p><p>Sociólogo de la Universidad Viña del Mar, magíster en Gestión de Proyectos Urbano-Regionales y magíster en Comunicación Política y Asuntos Públicos. Su trayectoria comprende asesoría legislativa, gestión pública, regulación de telecomunicaciones e investigación aplicada.</p><p>TechScope Chile es un proyecto independiente de inteligencia regulatoria que combina automatización, análisis documental, visualización de datos y acceso a fuentes públicas. Su finalidad es facilitar la comprensión de la agenda digital chilena.</p><p class="creator-actions"><a class="quiet-button" href="https://cl.linkedin.com/in/sebastian-elgueta-godoy">Perfil profesional en LinkedIn</a> <a class="quiet-button" href="https://selguetagodoy.github.io/">Portafolio de proyectos</a> <a class="quiet-button" href="https://selguetagodoy.github.io/healthscope/">HealthScope Chile</a></p></section><h2>Contacto</h2><p><a href="https://cl.linkedin.com/in/sebastian-elgueta-godoy" target="_blank" rel="noopener noreferrer">LinkedIn del creador ↗</a></p><p><a href="mailto:e.elguetagodoy@gmail.com">e.elguetagodoy@gmail.com</a></p><p><a class="button" href="mailto:e.elguetagodoy@gmail.com?subject=Solicitud%20de%20demo%20TechScope%20Chile">Solicitar demo</a></p></section></main></body></html>'''
    atomic_text(SITE/"acerca"/"index.html",about)

    from .document_page import render_record
    for r in records:
        key=slug(r)
        atomic_text(SITE/"registro"/key/"index.html",render_record(r,key,BASE,title_overrides))
    # Withdraw static pages for records excluded by the quality gate.
    valid={slug(r) for r in records}
    for file in (SITE/"registro").glob("*/index.html"):
        if file.parent.name not in valid: file.unlink()
