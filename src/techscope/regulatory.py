"""Build public regulatory library, obligations, OIV and calendar views."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from html import escape
import unicodedata
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from .storage import DATA, SITE, atomic_json, atomic_text, read_json

BASE = "https://selguetagodoy.github.io/techscope-chile/"
VERIFIED_ON = "2026-11-28"


def _e(value):
    return escape(str(value or ""), quote=True)


def _norm(value):
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def _instrument_type(item):
    value = item.get("instrument_type") or item.get("kind") or "Documento"
    return str(value)


def _framework_rows(framework):
    rows = []
    for index, item in enumerate(framework):
        instrument_id = str(item.get("id") or "instrumento-" + str(index + 1))
        date_basis = str(item.get("source_date_basis") or "")
        date_value = item.get("publication_date") or item.get("date")
        verified_publication = bool(date_value and date_basis.casefold().startswith("publicación en diario oficial"))
        rows.append({
            "id": instrument_id,
            "instrument_id": instrument_id,
            "title": item.get("title") or instrument_id,
            "instrument_number": item.get("instrument_number") or instrument_id,
            "instrument_type": _instrument_type(item),
            "authority": item.get("authority") or "Organismo no informado",
            "publication_date": date_value if verified_publication else None,
            "reference_date": date_value,
            "effective_date": item.get("effective_date"),
            "date_label": date_basis or "Fecha de referencia documental",
            "status": item.get("status") or "Manual",
            "sector": item.get("sector") or "Regulación digital",
            "subjects": item.get("subjects") or ([item.get("scope")] if item.get("scope") else []),
            "scope": item.get("scope"),
            "summary": item.get("summary"),
            "deadline": item.get("deadline"),
            "related_instruments": item.get("related_instruments") or [],
            "related_urls": item.get("related_urls") or [],
            "url": item.get("url"),
            "verified_on": item.get("verified_on"),
            "validation_status": item.get("validation_status") or "Referencia oficial; revisar vigencia y aplicabilidad en la fuente.",
            "date_basis": item.get("source_date_basis") or "reference",
            "calendar_event": item.get("calendar_event"),
        })
    return rows


def _page(slug, title, description, content):
    return f"""<!doctype html>
<html lang="es-CL">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base href="../">
  <title>{_e(title)} | TechScope Chile</title>
  <meta name="description" content="{_e(description)}">
  <link rel="canonical" href="{BASE}{slug}/">
  <link rel="stylesheet" href="assets/styles.css?v=20261129-regulatory">
  <script src="assets/regulatory.js?v=20261204-dark-signal-agenda" defer></script>
</head>
<body data-regulatory-view="{_e(slug)}">
  <a class="skip-link" href="#main">Saltar al contenido</a>
  <header class="sector-header regulatory-header">
    <a class="sector-logo" href="./">TECHSCOPE CHILE</a>
    <a href="ciberseguridad/">Ciberseguridad</a>
    <a href="ia-datos/">IA y datos</a>
    <a href="economia-digital/">Economía digital</a>
    <a href="biblioteca/">Biblioteca</a>
    <a href="obligaciones/">Obligaciones</a>
    <a href="oiv/">Registro OIV</a>
    <a href="calendario/">Calendario</a>
  </header>
  <main id="main" class="wrap regulatory-main">
    <nav class="breadcrumb" aria-label="Ruta"><a href="./">Inicio</a> / {_e(title)}</nav>
    {content}
  </main>
  <footer class="page-footer"><span>TECHSCOPE CHILE · Fuentes oficiales y trazabilidad documental.</span><span>Fechas presentadas en America/Santiago cuando corresponde.</span></footer>
</body>
</html>
"""


def build_regulatory():
    framework = read_json(DATA / "curated/regulatory_framework.json", [])
    obligations_doc = read_json(DATA / "curated/cyber_obligations.json", [])
    obligations = obligations_doc.get("items", []) if isinstance(obligations_doc, dict) else obligations_doc
    oiv_doc = read_json(DATA / "curated/oiv_registry.json", [])
    oiv = oiv_doc.get("items", []) if isinstance(oiv_doc, dict) else oiv_doc
    library = _framework_rows(framework)
    by_name = Counter(_norm(row.get("name")) for row in oiv if row.get("name"))
    unique_names = len(by_name)
    repeated_names = sum(1 for count in by_name.values() if count > 1)
    stage_counts = {str(stage): sum(1 for row in oiv if str(row.get("stage")) == str(stage)) for stage in (1, 2)}
    captured = datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="minutes")
    atomic_json(SITE / "data/regulatory-library.json", {
        "generated_at": captured,
        "verified_on": max((str(x.get("verified_on") or "") for x in library), default=VERIFIED_ON),
        "item_count": len(library),
        "items": library,
    })
    atomic_json(SITE / "data/cyber-obligations.json", {
        "generated_at": captured, "item_count": len(obligations), "items": obligations,
    })
    atomic_json(SITE / "data/oiv-register.json", {
        "generated_at": captured,
        "verified_on": VERIFIED_ON,
        "record_count": len(oiv),
        "unique_names": unique_names,
        "repeated_names": repeated_names,
        "resolution_count": len({str(x.get("resolution")) for x in oiv}),
        "stage_counts": stage_counts,
        "items": oiv,
        "method": "Transcripción de nóminas finales publicadas por ANCI. Los registros conservan su resolución, etapa, página y posición de origen; las repeticiones entre procedimientos se mantienen como registros documentales.",
    })
    def calendar_rows(rows):
        calendar = []
        seen = set()
        for row in rows:
            date = row.get("closing_date") or row.get("date")
            if not date or not row.get("id") or row["id"] in seen:
                continue
            seen.add(row["id"])
            calendar.append({
                "id": row["id"], "date": str(date)[:10], "title": row.get("title"),
                "organization": row.get("organization") or row.get("authority"),
                "kind": row.get("kind") or row.get("type") or "Hito regulatorio",
                "sector": row.get("sector") or "Regulación digital",
                "date_basis": row.get("date_basis") or "extracted",
                "status": row.get("status") or "Fecha identificada",
                "evidence": row.get("evidence") or row.get("summary"),
                "related_instruments": row.get("related_instruments") or [],
                "url": row.get("url"),
            })
        return sorted(calendar, key=lambda x: (x["date"], x["title"] or ""))

    active_deadlines = read_json(SITE / "data/deadlines.json", {}).get("items", [])
    history_deadlines = read_json(SITE / "data/deadlines-history.json", {}).get("items", [])
    calendar = calendar_rows(active_deadlines)
    history_calendar = calendar_rows(history_deadlines)
    atomic_json(SITE / "data/regulatory-calendar.json", {
        "generated_at": captured, "item_count": len(calendar), "items": calendar,
    })
    atomic_json(SITE / "data/regulatory-calendar-history.json", {
        "generated_at": captured, "item_count": len(history_calendar), "items": history_calendar,
    })

    library_markup = """
    <section class="regulatory-hero"><p class="eyebrow">BIBLIOTECA NORMATIVA GLOBAL</p><h1>Biblioteca normativa</h1><p>Instrumentos y documentos regulatorios con fechas identificadas, sujetos, relaciones normativas y enlace a la fuente oficial. Una ficha no sustituye la revisión de vigencia en el texto original.</p><div class="regulatory-shortcuts"><a href="obligaciones/">Matriz de obligaciones</a><a href="oiv/">Registro de OIV</a><a href="calendario/">Calendario regulatorio</a></div></section>
    <section class="section regulatory-panel" aria-labelledby="library-title"><div class="section-heading"><div><h2 id="library-title">Instrumentos relacionados</h2><p id="reg-meta" aria-live="polite">Cargando biblioteca…</p></div><button class="quiet-button" id="reg-export" type="button">Descargar CSV</button></div>
    <form class="filters reg-filters" onsubmit="return false"><label>Buscar<input id="reg-query" type="search" placeholder="Ley, resolución, autoridad o materia"></label><label>Tipo<select id="reg-type"><option value="">Todos</option></select></label><label>Observatorio<select id="reg-sector"><option value="">Todos</option></select></label><label>Estado<select id="reg-status"><option value="">Todos</option></select></label></form>
    <div class="table-scroll"><table class="data-table regulatory-table"><thead><tr><th>Publicación / vigencia</th><th>Instrumento</th><th>Autoridad · materia</th><th>Estado y validación</th><th>Fuente</th></tr></thead><tbody id="reg-results"><tr><td colspan="5">Cargando…</td></tr></tbody></table></div></section>
    """
    obligations_markup = """
    <section class="regulatory-hero"><p class="eyebrow">OBSERVATORIO DE CIBERSEGURIDAD · LEY 21.663</p><h1>Matriz de obligaciones</h1><p>Consulta las obligaciones y su alcance según la categoría de sujeto, fundamento jurídico, plazo y autoridad. La aplicación a una entidad depende de la ley y de su calificación formal.</p><div class="regulatory-shortcuts"><a href="biblioteca/">Biblioteca normativa</a><a href="oiv/">Registro de OIV</a><a href="calendario/">Calendario regulatorio</a></div></section>
    <section class="section regulatory-panel"><div class="section-heading"><div><h2>Obligaciones documentadas</h2><p id="reg-meta" aria-live="polite">Cargando matriz…</p></div><button class="quiet-button" id="reg-export" type="button">Descargar CSV</button></div>
    <form class="filters reg-filters" onsubmit="return false"><label>Buscar<input id="reg-query" type="search" placeholder="Obligación, artículo, sujeto o plazo"></label><label>Sujeto<select id="reg-group"><option value="">Todos</option></select></label><label>Materia<select id="reg-sector"><option value="">Todas</option></select></label><label>Estado<select id="reg-status"><option value="">Todos</option></select></label></form>
    <div id="reg-results" class="obligation-list"><p class="empty-state">Cargando…</p></div>
    <p class="footnote">Plazos y sujetos se muestran según el fundamento citado. En particular, los plazos de reporte varían si el incidente afecta servicios esenciales y si el prestador es OIV.</p></section>
    """
    oiv_markup = """
    <section class="regulatory-hero"><p class="eyebrow">OBSERVATORIO DE CIBERSEGURIDAD · CALIFICACIÓN FORMAL</p><h1>Operadores de importancia vital</h1><p>Nóminas finales documentadas en resoluciones de calificación de ANCI. La tabla distingue procedimiento, resolución y ubicación del registro en el documento oficial.</p><div id="oiv-kpis" class="oiv-kpis"></div></section>
    <section class="section regulatory-panel"><div class="section-heading"><div><h2>Registros de resoluciones</h2><p id="reg-meta" aria-live="polite">Cargando registro…</p></div><button class="quiet-button" id="reg-export" type="button">Descargar CSV filtrado</button></div>
    <form class="filters reg-filters" onsubmit="return false"><label>Buscar entidad<input id="reg-query" type="search" placeholder="Razón social o institución"></label><label>Sector<select id="reg-sector"><option value="">Todos</option></select></label><label>Resolución<select id="reg-resolution"><option value="">Todas</option></select></label><label>Procedimiento<select id="reg-stage"><option value="">Todos</option><option value="1">Primero</option><option value="2">Segundo</option></select></label><label>Estado<select id="reg-status"><option value="">Todos</option></select></label></form>
    <div class="table-scroll"><table class="data-table regulatory-table"><thead><tr><th>Entidad</th><th>Sector</th><th>Procedimiento</th><th>Resolución / fecha</th><th>Estado</th><th>Fuente</th></tr></thead><tbody id="reg-results"><tr><td colspan="6">Cargando…</td></tr></tbody></table></div><nav id="reg-pagination" class="reg-pagination" aria-label="Páginas del registro"></nav>
    <p class="footnote">Las 1.154 filas corresponden a menciones documentales en dos procedimientos finales; se mantienen los registros repetidos entre nóminas. El nombre no equivale a una razón social validada en el SII. No se publica RUT ni domicilio.</p></section>
    """
    calendar_markup = """
    <section class="regulatory-hero"><p class="eyebrow">AGENDA REGULATORIA · HITOS Y FECHAS</p><h1>Agenda regulatoria y tecnológica</h1><p>Sesiones, plazos regulatorios, encuentros empresariales y actividades sectoriales, con enlaces a sus fuentes. El tipo de fecha aclara si fue publicada, extraída o calculada.</p><div class="regulatory-shortcuts"><a href="biblioteca/">Biblioteca normativa</a><a href="obligaciones/">Obligaciones</a><a href="oiv/">Registro de OIV</a><a href="plazos.ics" download>Descargar calendario ICS</a></div></section>
    <section class="section regulatory-panel"><div class="section-heading"><div><h2>Agenda y eventos</h2><p id="reg-meta" aria-live="polite">Cargando calendario…</p></div><button class="quiet-button" id="reg-export" type="button">Descargar CSV</button></div>
    <form class="filters reg-filters" onsubmit="return false"><label>Buscar<input id="reg-query" type="search" placeholder="Materia, entidad o norma"></label><label>Período<select id="reg-period"><option value="7">Próximos 7 días</option><option value="30">Próximos 30 días</option><option value="90">Próximos 90 días</option><option value="month">Mes seleccionado</option><option value="history">Historial vencido</option><option value="all">Todas las fechas</option></select></label><label>Mes<input id="reg-month" type="month"></label><label>Tipo<select id="reg-type"><option value="">Todos</option></select></label></form>
    <div id="reg-results" class="calendar-list"><p class="empty-state">Cargando…</p></div><p class="footnote">Las fechas calculadas se distinguen de cierres confirmados por una autoridad. La fecha no acredita cumplimiento ni aprobación.</p></section>
    """
    pages = {
        "biblioteca": ("Biblioteca normativa", "Leyes, reglamentos, resoluciones e instrumentos oficiales relacionados con ciberseguridad y regulación digital.", library_markup),
        "obligaciones": ("Obligaciones de ciberseguridad", "Matriz consultable de obligaciones derivadas de la Ley 21.663, con sujeto, fundamento, plazo y fuente oficial.", obligations_markup),
        "oiv": ("Registro de operadores de importancia vital", "Nóminas finales de operadores de importancia vital, verificables contra las resoluciones oficiales de ANCI.", oiv_markup),
        "calendario": ("Calendario regulatorio", "Consultas, plazos, fechas de vigencia e hitos regulatorios con fecha y fundamento identificados.", calendar_markup),
    }
    for slug, (title, description, markup) in pages.items():
        atomic_text(SITE / slug / "index.html", _page(slug, title, description, markup))
    sitemap = SITE / "sitemap.xml"
    if sitemap.exists():
        tree = ET.parse(sitemap)
        root = tree.getroot()
        namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        existing = {node.text for node in root.findall(namespace + "url/" + namespace + "loc")}
        for slug in pages:
            url = BASE + slug + "/"
            if url not in existing:
                node = ET.SubElement(root, namespace + "url")
                ET.SubElement(node, namespace + "loc").text = url
        atomic_text(sitemap, ET.tostring(root, encoding="unicode"))
