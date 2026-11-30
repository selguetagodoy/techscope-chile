from __future__ import annotations

import html
import json
import csv
import io
from xml.sax.saxutils import escape as xml_escape
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .editorial import partition, publication_time, ranked_editorial
from .pipeline import iso, now_utc, parse_instant
from .storage import DATA, ROOT, SITE, atomic_json, atomic_text, read_json
from .static_pages import editorial_title
from email.utils import format_datetime
from urllib.parse import urljoin


def _range_for(kind: str, now: datetime, previous_cursor: str | None, timezone_name: str):
    local = now.astimezone(ZoneInfo(timezone_name))
    if kind == "daily":
        # Every run updates the same local-day edition, never an incremental fragment.
        start = now - timedelta(hours=24)
        return start, now, "daily"
    if kind == "weekly":
        return now - timedelta(days=7), now, "weekly"
    if kind == "monthly":
        first_this_month = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = first_this_month.astimezone(timezone.utc)
        previous_month_end = first_this_month
        previous_month_start = (first_this_month - timedelta(days=1)).replace(day=1)
        return previous_month_start.astimezone(timezone.utc), end, "monthly"
    raise ValueError(f"Tipo de reporte desconocido: {kind}")


def _record_time(record: dict):
    return parse_instant(record.get("last_change_at") or record.get("first_seen_at"))


def _regulatory_in_window(items: list[dict], start: datetime, end: datetime, timezone_name: str):
    zone = ZoneInfo(timezone_name)
    first_day = start.astimezone(zone).date()
    end_local = end.astimezone(zone)
    last_day = end_local.date()
    if (end_local.hour, end_local.minute, end_local.second, end_local.microsecond) == (0, 0, 0, 0):
        from datetime import timedelta
        last_day -= timedelta(days=1)
    selected = []
    for item in items:
        basis = str(item.get("source_date_basis") or "").casefold()
        published = item.get("publication_date")
        if not published or not basis.startswith("publicación en diario oficial"):
            continue
        try:
            day = datetime.strptime(str(published)[:10], "%Y-%m-%d").date()
        except ValueError:
            continue
        if first_day <= day <= last_day:
            selected.append(item)
    return sorted(selected, key=lambda row: (str(row.get("publication_date") or ""), str(row.get("id") or "")))


def _coverage(status_doc: dict, sources_config: dict, now: datetime):
    rows = {r.get("id"): r for r in status_doc.get("sources", [])}
    errors = []
    for source in sources_config.get("sources", []):
        if not source.get("enabled", True):
            continue
        row = rows.get(source["id"], {})
        attempt_status = row.get("status", "not_run")
        last_success = parse_instant(row.get("last_success_at"))
        interval = max(1, int(source.get("frequency_hours", 24)))
        stale_after = timedelta(hours=max(2 * interval, 6))
        if attempt_status == "unconfigured":
            errors.append(f"{source['name']} (integración en preparación)")
        elif attempt_status == "error":
            errors.append(f"{source['name']} (no disponible temporalmente)")
        elif attempt_status == "not_run" or last_success is None:
            errors.append(f"{source['name']} (sin captura exitosa)")
        elif now - last_success > stale_after:
            errors.append(f"{source['name']} (último éxito {row.get('last_success_at')})")
    return errors


def canonical_editions(items, timezone_name="America/Santiago"):
    """Expose one edition per local day/week/month, preferring stable daily IDs."""
    zone = ZoneInfo(timezone_name)
    editions = {}
    for item in items:
        kind = item.get("kind")
        stamp = parse_instant(item.get("generated_at"))
        period = parse_instant(item.get("period_start")) or stamp
        if kind == "daily" and stamp:
            key = ("daily", stamp.astimezone(zone).date().isoformat())
        elif kind == "weekly" and period:
            key = ("weekly", period.astimezone(zone).strftime("%G-W%V"))
        elif kind == "monthly" and period:
            key = ("monthly", period.astimezone(zone).strftime("%Y-%m"))
        else:
            key = ("other", item.get("report_id"))
        old = editions.get(key)
        report_id = str(item.get("report_id") or "")
        stable = kind == "daily" and len(report_id) == 14 and report_id.endswith("-daily")
        score = lambda row: (
            row.get("kind") == "daily" and len(str(row.get("report_id") or "")) == 14 and str(row.get("report_id") or "").endswith("-daily"),
            int(row.get("item_count") or 0) > 0,
            str(row.get("generated_at") or ""),
        )
        if old is None or score(item) > score(old):
            editions[key] = item
    return sorted(editions.values(), key=lambda row: str(row.get("generated_at") or ""), reverse=True)


def _visible_editions(items, timezone_name, now):
    """Keep positive editions and today's clean no-news daily cut only."""
    zone = ZoneInfo(timezone_name)
    today = now.astimezone(zone).date()
    visible = []
    for item in items:
        try:
            has_items = int(item.get("item_count") or 0) > 0
        except (TypeError, ValueError):
            has_items = False
        stamp = parse_instant(item.get("generated_at"))
        current_empty_daily = (
            item.get("kind") == "daily"
            and stamp is not None
            and stamp.astimezone(zone).date() == today
        )
        if has_items or current_empty_daily:
            visible.append(item)
    return canonical_editions(visible, timezone_name)

def _write_feed(index, now, timezone_name):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "TechScope Chile · Reportes"
    ET.SubElement(channel, "description").text = "Cortes editoriales con novedades verificables de regulación y economía digital de Chile."
    base_url = "https://selguetagodoy.github.io/techscope-chile/"
    ET.SubElement(channel, "link").text = base_url
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(now.astimezone(ZoneInfo(timezone_name)))
    latest_daily = next((row for row in index if row.get("kind") == "daily"), None)
    if latest_daily and int(latest_daily.get("item_count") or 0) > 0:
        entry = ET.SubElement(channel, "item")
        stamp = parse_instant(latest_daily.get("generated_at"))
        label = stamp.astimezone(ZoneInfo(timezone_name)).strftime("%d/%m/%Y") if stamp else ""
        ET.SubElement(entry, "title").text = latest_daily.get("title") or f"Corte del {label}"
        ET.SubElement(entry, "link").text = urljoin(base_url, latest_daily.get("html_url") or latest_daily.get("markdown_url") or "")
        ET.SubElement(entry, "guid", isPermaLink="false").text = latest_daily.get("report_id", "")
        ET.SubElement(entry, "description").text = f"{latest_daily.get('item_count', 0)} novedades · cobertura {latest_daily.get('coverage', 'no declarada')}"
        item_time = parse_instant(latest_daily.get("generated_at"))
        ET.SubElement(entry, "pubDate").text = format_datetime(item_time.astimezone(ZoneInfo(timezone_name))) if item_time else ""
    atomic_text(SITE / "feed.xml", ET.tostring(rss, encoding="unicode", xml_declaration=True))


def generate(kind: str = "daily"):
    now = now_utc()
    source_cfg = read_json(ROOT / "config/sources.json", {"timezone": "America/Santiago", "sources": []})
    timezone_name = source_cfg.get("timezone", "America/Santiago")
    state = read_json(DATA / "state.json", {"http": {}, "sources": {}, "report_cursors": {}})
    state.setdefault("report_cursors", {})
    cursor_key = kind
    cursor = state["report_cursors"].get(cursor_key)
    start, end, _ = _range_for(kind, now, cursor, timezone_name)
    records = read_json(DATA / "records.json", [])
    from .editorial import canonical_url
    existing_urls = {canonical_url(r) for r in records}
    for r in read_json(DATA / "curated/media_seed.json", []):
        url = canonical_url(r)
        if url[0] and url not in existing_urls:
            records.append(r); existing_urls.add(url)
    status = read_json(DATA / "source_status.json", {"generated_at": None, "overall": "not_run", "sources": []})
    records, _ = partition(records, read_json(DATA / "editorial_approvals.json", {}))
    changed = [r for r in records if r.get("editorial_status") in {"reviewed", "source_validated", "attributed_media"} and (t := publication_time(r)) and start < t <= end]
    changed = ranked_editorial(changed, now)
    regulatory_items = _regulatory_in_window(
        read_json(DATA / "curated/regulatory_framework.json", []), start, end, timezone_name
    )
    if not changed and not regulatory_items and kind != "daily":
        existing = read_json(SITE / "reportes/index.json", [])
        visible = _visible_editions(existing, timezone_name, now)
        atomic_json(SITE / "reportes/index.json", visible[:120])
        _write_feed(visible, now, timezone_name)
        return {"kind":kind,"item_count":0,"published":False,"reason":"sin novedades verificables"}
    coverage_errors = _coverage(status, source_cfg, now)
    generated_local = now.astimezone(ZoneInfo(timezone_name))
    report_id = f"{generated_local.strftime('%Y%m%d')}-{kind}" if kind == "daily" else (f"{generated_local.strftime('%G-W%V')}-weekly" if kind=="weekly" else f"{start.astimezone(ZoneInfo(timezone_name)).strftime('%Y%m')}-monthly")
    coverage_label = "cobertura parcial" if coverage_errors else "cobertura activa"
    month_abbreviations = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
    def display_stamp(value):
        parsed = parse_instant(value)
        if not parsed:
            return str(value or "Fecha no confirmada")
        local = parsed.astimezone(ZoneInfo(timezone_name))
        return f"{local.day} {month_abbreviations[local.month - 1]} {local.year}, {local.hour:02d}:{local.minute:02d} h de Chile"
    local_start_label = display_stamp(start.isoformat())
    local_end_label = display_stamp(end.isoformat())
    titles = {"daily": "Reporte diario", "weekly": "Destaques semanales", "monthly": "Compendio mensual"}
    if kind == "daily":
        months = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
        titles[kind] = f"Corte del {generated_local.day} de {months[generated_local.month - 1]}"
    md = [
        f"# {titles[kind]}",
        "",
        f"**Ventana consultada:** {local_start_label} – {local_end_label}",
        f"**Cobertura:** {coverage_label}",
        "",
    ]
    if coverage_errors:
        md += ["La cobertura es parcial. Consulte el catálogo de fuentes para conocer su disponibilidad.", ""]
    if not changed and not regulatory_items:
        if coverage_errors:
            md.append("No hay registros validados con fecha de publicación confirmada en este período. La cobertura fue parcial.")
        else:
            md.append("No hay registros validados con fecha de publicación confirmada en este período.")
    elif changed:
        md.append(f"Documentos oficiales y cobertura sectorial atribuida: **{len(changed)}**.")
        md.append("")
        for record in changed:
            date = display_stamp(record.get("published_at")) if record.get("published_at") else "Fecha de publicación no declarada"
            org = record.get("organization") or "Organismo no identificado"
            if record.get("editorial_status") == "attributed_media": org = "Prensa / posición atribuida: " + org
            md.append(f"- **[{editorial_title(record)}]({record['url']})** — {org} · {date}")
            if record.get("summary"):
                md.append(f"  {record['summary']}")
            if record.get("bulletin"):
                md.append(f"  Boletín: {record['bulletin']}")
            md.append("")
    if regulatory_items:
        md += ["## Instrumentos regulatorios publicados en el período", "",
               f"Publicaciones en Diario Oficial verificadas: **{len(regulatory_items)}**.", ""]
        for item in regulatory_items:
            authority = item.get("authority") or "Organismo no identificado"
            number = item.get("instrument_number") or item.get("id") or "Instrumento"
            display_name = editorial_title(item)
            md.append(f"- **[{number} · {display_name}]({item.get('url')})** — {authority} · publicado {item.get('publication_date')}.")
            md.append(f"  {item.get('summary') or ''} Estado de referencia: {item.get('status') or 'Estado no informado'}.")
            md.append("")
    from .monthly_events import upcoming_confirmed
    agenda=upcoming_confirmed(read_json(SITE/"data/monthly-events.json",{}).get("items",[]),generated_local.date().isoformat(),7 if kind!="monthly" else 30)
    md += ["","## Próxima agenda confirmada (no contabilizada como novedad publicada)",""]
    for r in agenda:
        md.append(f"- **[{r['title']}]({r['url']})** - {r['date']} {r.get('start_time') or ''} · {r.get('organization')} · {r.get('status')}")
    if not agenda:md.append("Sin actividades confirmadas en la ventana consultada.")
    markdown = "\n".join(md).rstrip() + "\n"
    plain = markdown.replace("**", "").replace("# ", "").replace("[", "").replace("](", " — ").replace(")", "")
    root = SITE / "reportes" / generated_local.strftime("%Y/%m")
    md_path = root / f"{report_id}.md"
    txt_path = root / f"{report_id}.txt"
    html_path = root / f"{report_id}.html"
    csv_path = root / f"{report_id}.csv"
    pdf_path = root / f"{report_id}.pdf"
    summary = {
        "report_id": report_id, "kind": kind, "title": titles[kind],
        "generated_at": iso(now), "timezone": timezone_name,
        "period_start": iso(start), "period_end": iso(end),
        "coverage": coverage_label,
        "record_ids": [r["id"] for r in changed],
        "regulatory_item_ids": [r.get("id") for r in regulatory_items],
        "agenda_item_count": len(agenda),
        "agenda_ids": [r["id"] for r in agenda],
        "record_item_count": len(changed),
        "regulatory_item_count": len(regulatory_items),
        "item_count": len(changed) + len(regulatory_items),
        "markdown_url": str(md_path.relative_to(SITE)).replace("\\", "/"),
        "text_url": str(txt_path.relative_to(SITE)).replace("\\", "/"),
        "html_url": str(html_path.relative_to(SITE)).replace("\\", "/"),
        "csv_url": str(csv_path.relative_to(SITE)).replace("\\", "/"),
        "pdf_url": str(pdf_path.relative_to(SITE)).replace("\\", "/"),
    }
    atomic_text(md_path, markdown)
    atomic_text(txt_path, plain)
    def html_line(line):
        safe = html.escape(line)
        safe = __import__("re").sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
        safe = __import__("re").sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" rel="noopener noreferrer">\1</a>', safe)
        return safe
    html_body = "\n".join(f"<p>{html_line(line)}</p>" for line in md if line.strip())
    atomic_text(html_path, f"<!doctype html><html lang=\"es-CL\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>{html.escape(titles[kind])} | TechScope Chile</title></head><body><main><h1>{html.escape(titles[kind])}</h1>{html_body}</main></body></html>\n")
    # Generate a printable, text-searchable PDF from the same verified report.
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.enums import TA_LEFT
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ScopeBody", fontName="Helvetica", fontSize=9, leading=13, textColor=colors.HexColor("#334155"), spaceAfter=6, alignment=TA_LEFT))
    styles.add(ParagraphStyle(name="ScopeHeading", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=colors.HexColor("#0F4C81"), spaceAfter=10))
    story = [Paragraph("TECHSCOPE CHILE", styles["ScopeHeading"])]
    for line in md:
        if not line.strip():
            continue
        clean = xml_escape(line.replace("**", "").replace("# ", "").replace("## ", ""))
        clean = __import__("re").sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" color="#0F4C81">\1</a>', clean)
        story.append(Paragraph(clean, styles["ScopeHeading"] if line.startswith("#") else styles["ScopeBody"]))
    root.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(pdf_path), pagesize=A4, title=titles[kind], author="TechScope Chile", rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42).build(story)
    csv_buffer = io.StringIO(newline="")
    fields = ("source_class", "id", "published_at", "record_type", "title", "organization", "bulletin", "status", "summary", "related_instruments", "date_basis", "url")
    writer = csv.DictWriter(csv_buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    def csv_safe(value):
        text = "" if value is None else str(value)
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text
    csv_rows = [
        {"source_class": "Radar", **record}
        for record in changed
    ]
    csv_rows.extend({
        "source_class": "Marco regulatorio",
        "id": item.get("id"),
        "published_at": item.get("publication_date"),
        "record_type": item.get("instrument_type") or item.get("kind"),
        "title": item.get("title"),
        "organization": item.get("authority"),
        "status": item.get("status"),
        "summary": item.get("summary"),
        "related_instruments": " | ".join(item.get("related_instruments", [])),
        "date_basis": item.get("source_date_basis"),
        "url": item.get("url"),
    } for item in regulatory_items)
    csv_rows.extend({"source_class":"Agenda futura","id":r["id"],"record_type":r.get("category"),"title":r["title"],"organization":r.get("organization"),"status":r.get("status"),"summary":"Fecha de actividad: "+r["date"],"date_basis":r.get("date_basis"),"url":r["url"]} for r in agenda)
    writer.writerows({key: csv_safe(record.get(key)) for key in fields} for record in csv_rows)
    atomic_text(csv_path, "\ufeff" + csv_buffer.getvalue())
    atomic_json(root / f"{report_id}.json", summary)
    if kind == "weekly":
        weekly_items = sorted(changed, key=lambda r: (r.get("last_change_at") or r.get("published_at") or "", r.get("title", "")), reverse=True)
        for item in regulatory_items:
            weekly_items.append({
                "id": "regulatory-" + str(item.get("id") or item.get("publication_date")),
                "title": (item.get("id") or item.get("instrument_number") or "Instrumento regulatorio") + " · " + (item.get("title") or ""),
                "summary": item.get("summary"),
                "url": item.get("url"),
                "organization": item.get("authority"),
                "published_at": item.get("publication_date"),
                "record_type": "norma",
                "source_id": "bcn-leychile",
                "regulatory_item": True,
            })
        weekly_items = ranked_editorial(weekly_items, now)
        atomic_json(SITE / "data/weekly.json", {
            "generated_at": iso(now),
            "period_start": iso(start),
            "period_end": iso(end),
            "coverage": coverage_label,
            "record_item_count": len(changed),
            "regulatory_item_count": len(regulatory_items),
            "regulatory_item_ids": [r.get("id") for r in regulatory_items],
            "item_count": len(changed) + len(regulatory_items),
            "message": "No hay novedades confirmadas para este período. Consulta el radar y las fuentes originales." if not changed and not regulatory_items else "Novedades registradas durante los últimos siete días.",
            "items": [{k: r.get(k) for k in ("id", "title", "summary", "url", "organization", "published_at", "last_change_at", "editorial_status", "record_type", "regulatory_item")} for r in weekly_items[:8]],
        })
    index = read_json(SITE / "reportes/index.json", [])
    index = _visible_editions([summary] + index, timezone_name, now)
    atomic_json(SITE / "reportes/index.json", index[:120])
    _write_feed(index, now, timezone_name)
    state["report_cursors"][cursor_key] = iso(now)
    atomic_json(DATA / "state.json", state)
    return summary

