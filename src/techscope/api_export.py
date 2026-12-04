"""Project TechScope's public, editorially reviewed snapshots to the static API."""

from __future__ import annotations

from .static_api import make_item, publish
from .static_pages import BASE
from .storage import DATA, SITE, read_json


def matches_topic(row, terms):
    """Require documentary evidence, not just a preassigned tag.

    General financial market movements with incidental technology mentions
    are excluded from thematic API collections, not deleted from the archive.
    """
    import re
    import unicodedata

    def norm(value):
        return "".join(c for c in unicodedata.normalize("NFKD", str(value or "")).casefold()
                       if not unicodedata.combining(c))

    title = norm(row.get("title"))
    summary = norm(row.get("summary"))
    document = title + " " + summary
    # A market-led headline may mention cyber risks without documenting a
    # regulation, incident, obligation, or policy. Preserve substantive news.
    market_lead = re.search(r"^(?:el |la )?(?:dolar|euro|peso chileno|bolsa(?: de santiago)?|wall street|ipsa)\b", title)
    market_move = re.search(r"\b(?:sube|baja|cae|avanza|retrocede|cotiza|cierra|se dispara|se deprecia|se aprecia)\b", title)
    substantive = re.search(r"\b(?:ley|proyecto de ley|reglamento|resolucion|normativa|consulta publica|ciberataque|ataque informatico|vulnerabilidad|brecha de datos|incidente informatico|sancion)\b", title)
    if row.get("editorial_status") == "attributed_media" and market_lead and market_move and not substantive:
        return False
    return any(norm(term) in document for term in terms)


def build_api(records, status, stats):
    from datetime import datetime, timezone
    generated = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    eligible = [row for row in records if row.get("editorial_status") in
                {"reviewed", "source_validated", "attributed_media"}]

    def record(row):
        value = make_item(row, date="document_date", organization="organization",
                          detail=lambda x: BASE + x["detail_url"],
                          fields=("bulletin", "tags", "source_id", "event_date", "published_at", "category_ids"))
        if value:
            value["date"] = row.get("document_date") or row.get("published_at") or ""
            value["verification_status"] = row["editorial_status"]
            value["record_type"] = row.get("record_type")
            value["source_updated_at"] = row.get("last_change_at")
        return value

    def convert(rows, **opts):
        return [item for row in rows if (item := make_item(row, **opts))]

    def verified(rows):
        return [item for row in rows if (item := record(row))]

    sources = read_json(SITE / "data/sources.json", [])
    framework = read_json(DATA / "curated/regulatory_framework.json", [])
    regulations = verified([r for r in eligible if r.get("record_type") == "norma"])
    for row in framework:
        item = make_item(row, date="date", organization="authority",
                         fields=("sector", "kind", "scope", "verified_on", "instrument_number", "effective_date"))
        if item:
            item["id"] = "framework:" + item["id"]
            item["verification_status"] = row.get("validation_status", "Referencia documental")
            regulations.append(item)
    legislation = verified([r for r in eligible if r.get("record_type") in
                            {"proyecto", "proyecto_ley", "indicacion", "informe_legislativo", "votacion"}])
    sea = read_json(DATA / "datasets/sea-e-seia-datacenters.json", {})
    centers = convert(sea.get("items", []), key="project_id", date="date", organization="owner",
                      fields=("region", "commune", "investment_usd", "presentation", "status", "milestone", "note"))
    for item in centers:
        item["id"] = "seia:" + item["id"]
        item["verification_status"] = "Expediente identificado; comprobar estado actual en SEA"
    for row in read_json(DATA / "curated/data_centers.json", []):
        item = make_item(row, key="pertinence_id", date="date", organization="owner",
                         fields=("region", "commune", "milestone", "note", "investment_usd", "pertinence_status"))
        if item:
            item["id"] = "pertinence:" + item["id"]
            item["verification_status"] = "Compilación editorial; revisar origen y alcance de la nota"
            centers.append(item)
    stats_items = convert(stats.get("indicators", []), organization="source",
                          fields=("unit", "frequency", "period_start", "period_end", "observations", "as_of", "snapshot"))
    calendar = verified(read_json(SITE / "data/events.json", {}).get("items", []))
    for row in read_json(DATA / "curated/monthly_events.json", []):
        item = make_item(row, date="date", organization="organization", fields=("kind", "status", "start_time", "venue", "sector"))
        if item:
            item["id"] = "curated-event:" + item["id"]
            item["verification_status"] = "Agenda editorial; verificar en organizador"
            calendar.append(item)
    source_updated = status.get("generated_at")
    collections = {
        "sources": dict(items=convert(sources, title="name", organization="name", fields=("frequency_hours",)), source="Fuentes configuradas del observatorio", updated=source_updated,
                        scope="Fuentes institucionales y documentales configuradas", limitations="La inclusión no implica disponibilidad actual"),
        "regulations": dict(items=regulations, source="Captura editorial y marco regulatorio curado", updated=source_updated,
                            scope="Selección de normas y marcos del observatorio", limitations="No es un catastro completo; confirmar vigencia en la fuente"),
        "legislation": dict(items=legislation, source="Captura editorial legislativa", updated=source_updated,
                            scope="Proyectos, indicaciones, informes y votaciones registrados", limitations="Estados pueden cambiar después de la captura"),
        "artificial-intelligence": dict(items=verified([r for r in eligible if matches_topic(r, ("inteligencia artificial", "proyecto de ia", "algoritm"))]),
                                        source="Clasificación textual de registros revisados", updated=source_updated, scope="Menciones documentales sobre IA", limitations="Clasificación por texto; no presume vigencia legal"),
        "data-protection": dict(items=verified([r for r in eligible if matches_topic(r, ("datos personales", "protección de datos", "agencia de datos"))]),
                                source="Clasificación textual de registros revisados", updated=source_updated, scope="Menciones sobre datos personales", limitations="Clasificación por texto; no presume vigencia legal"),
        "cybersecurity": dict(items=verified([r for r in eligible if matches_topic(r, ("ciberseguridad", "cibersegur", "operadores de importancia vital"))]),
                              source="Clasificación textual de registros revisados", updated=source_updated, scope="Menciones sobre ciberseguridad", limitations="Clasificación por texto; no equivale a obligaciones consolidadas"),
        "data-centers": dict(items=centers, source="SEA e-SEIA y selección editorial de pertinencias", updated=sea.get("captured_at"),
                             scope="Expedientes SEIA identificados y consultas de pertinencia diferenciadas por prefijo", limitations="Incluye aprobados y otras etapas; no equivale a todos los proyectos en evaluación ni a capacidad operativa"),
        "telecommunications": dict(items=verified([r for r in eligible if matches_topic(r, ("telecomunic", "subtel", "portabilidad", "conectividad"))]),
                                   source="Clasificación textual de registros revisados", updated=source_updated, scope="Menciones sobre telecomunicaciones", limitations="Selección textual no exhaustiva"),
        "statistics": dict(items=stats_items, source="Indicadores compilados por TechScope", updated=stats.get("generated_at"),
                           scope="Series disponibles con unidades y períodos", limitations="Algunas series son instantáneas iniciales; revisar snapshot y fuente"),
        "calendar": dict(items=calendar, source="Agenda editorial y eventos del sitio", updated=source_updated,
                         scope="Eventos capturados y selección mensual", limitations="La agenda cambia; fecha de publicación y fecha del evento son distintas"),
        "public-procurement": dict(items=verified([r for r in eligible if r.get("record_type") == "licitacion"]),
                                   source="Captura editorial de licitaciones", updated=source_updated, scope="Procesos identificados por fuentes del observatorio", limitations="No acredita adjudicación ni ejecución; estados pueden cambiar"),
    }
    manifest = publish(SITE, BASE, "TechScope Chile", generated, collections)
    home = SITE / "index.html"
    if home.exists():
        content = home.read_text(encoding="utf-8")
        if 'id="developer-api-link"' not in content:
            home.write_text(content.replace("</main>", '<p id="developer-api-link"><a href="' + BASE + 'developers/">API pública y guía para desarrolladores</a></p></main>', 1), encoding="utf-8")
    return manifest
