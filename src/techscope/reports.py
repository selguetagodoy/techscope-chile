from __future__ import annotations

import html
import json
import csv
import io
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .pipeline import iso, now_utc, parse_instant
from .storage import DATA, ROOT, SITE, atomic_json, atomic_text, read_json


def _range_for(kind: str, now: datetime, previous_cursor: str | None, timezone_name: str):
    local = now.astimezone(ZoneInfo(timezone_name))
    if kind == "daily":
        start = parse_instant(previous_cursor)
        if start is None:
            start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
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
            errors.append(f"{source['name']} (pendiente de configuración: {row.get('error') or 'requisito de acceso'})")
        elif attempt_status == "error":
            errors.append(f"{source['name']} (falló: {row.get('error') or 'sin detalle'})")
        elif attempt_status == "not_run" or last_success is None:
            errors.append(f"{source['name']} (sin captura exitosa)")
        elif now - last_success > stale_after:
            errors.append(f"{source['name']} (último éxito {row.get('last_success_at')})")
    return errors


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
    status = read_json(DATA / "source_status.json", {"generated_at": None, "overall": "not_run", "sources": []})
    def time_for_report(record):
        if kind in {"daily", "weekly"}:
            return _record_time(record)
        return parse_instant(record.get("published_at")) or _record_time(record)
    changed = [r for r in records if (t := time_for_report(r)) and start < t <= end]
    changed.sort(key=lambda r: (r.get("last_change_at") or r.get("published_at") or "", r.get("title", "")))
    coverage_errors = _coverage(status, source_cfg, now)
    local_start = start.astimezone(ZoneInfo(timezone_name)).strftime("%d/%m/%Y %H:%M")
    local_end = end.astimezone(ZoneInfo(timezone_name)).strftime("%d/%m/%Y %H:%M")
    generated_local = now.astimezone(ZoneInfo(timezone_name))
    report_id = f"{generated_local.strftime('%Y%m%d-%H%M')}-{kind}"
    if coverage_errors:
        coverage_label = f"parcial · {len(coverage_errors)} fuentes con error, sin captura o desactualizadas"
    else:
        coverage_label = "correcta · conectores activos dentro de sus frecuencias"
    titles = {"daily": "Reporte diario", "weekly": "Destaques semanales", "monthly": "Compendio mensual"}
    md = [
        f"# {titles[kind]} · {generated_local.strftime('%d/%m/%Y %H:%M')} (America/Santiago)",
        "",
        f"**Ventana consultada:** {local_start} – {local_end}",
        f"**Cobertura:** {coverage_label}",
        "",
    ]
    if coverage_errors:
        md += ["**Fuentes con cobertura pendiente o error**", ""]
        md.extend(f"- {name}" for name in coverage_errors)
        md.append("")
    if not changed:
        if coverage_errors:
            md.append("No se detectaron novedades en las fuentes consultadas durante esta ventana. La cobertura fue parcial, por lo que esto no equivale a confirmar ausencia de novedades.")
        else:
            md.append("No se detectaron novedades en esta ventana; las fuentes activas consultadas se encuentran dentro de sus frecuencias configuradas.")
    else:
        md.append(f"Novedades detectadas: **{len(changed)}**.")
        md.append("")
        for record in changed:
            date = record.get("published_at") or "Fecha de publicación no declarada"
            org = record.get("organization") or "Organismo no identificado"
            md.append(f"- **[{record['title']}]({record['url']})** — {org} · {date}")
            if record.get("summary"):
                md.append(f"  {record['summary']}")
            if record.get("bulletin"):
                md.append(f"  Boletín: {record['bulletin']}")
            md.append("")
    markdown = "\n".join(md).rstrip() + "\n"
    plain = markdown.replace("**", "").replace("# ", "").replace("[", "").replace("](", " — ").replace(")", "")
    root = SITE / "reportes" / generated_local.strftime("%Y/%m")
    md_path = root / f"{report_id}.md"
    txt_path = root / f"{report_id}.txt"
    html_path = root / f"{report_id}.html"
    csv_path = root / f"{report_id}.csv"
    summary = {
        "report_id": report_id, "kind": kind, "title": titles[kind],
        "generated_at": iso(now), "timezone": timezone_name,
        "period_start": iso(start), "period_end": iso(end),
        "coverage": coverage_label,
        "coverage_errors": coverage_errors,
        "record_ids": [r["id"] for r in changed],
        "item_count": len(changed),
        "markdown_url": str(md_path.relative_to(SITE)).replace("\\", "/"),
        "text_url": str(txt_path.relative_to(SITE)).replace("\\", "/"),
        "html_url": str(html_path.relative_to(SITE)).replace("\\", "/"),
        "csv_url": str(csv_path.relative_to(SITE)).replace("\\", "/"),
    }
    atomic_text(md_path, markdown)
    atomic_text(txt_path, plain)
    def html_line(line):
        safe = html.escape(line)
        safe = __import__("re").sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
        safe = __import__("re").sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" rel="noopener noreferrer">\1</a>', safe)
        return safe
    html_body = "\n".join(f"<p>{html_line(line)}</p>" for line in md if line.strip())
    atomic_text(html_path, f"<!doctype html><html lang=\"es\"><meta charset=\"utf-8\"><title>{html.escape(titles[kind])}</title><main><h1>{html.escape(titles[kind])}</h1>{html_body}</main></html>\n")
    csv_buffer = io.StringIO(newline="")
    fields = ("id", "published_at", "record_type", "title", "organization", "bulletin", "status", "summary", "url")
    writer = csv.DictWriter(csv_buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    def csv_safe(value):
        text = "" if value is None else str(value)
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text
    writer.writerows({key: csv_safe(record.get(key)) for key in fields} for record in changed)
    atomic_text(csv_path, "\ufeff" + csv_buffer.getvalue())
    atomic_json(root / f"{report_id}.json", summary)
    if kind == "weekly":
        weekly_items = sorted(changed, key=lambda r: (r.get("last_change_at") or r.get("published_at") or "", r.get("title", "")), reverse=True)
        atomic_json(SITE / "data/weekly.json", {
            "generated_at": iso(now),
            "period_start": iso(start),
            "period_end": iso(end),
            "coverage": coverage_label,
            "coverage_errors": coverage_errors,
            "item_count": len(changed),
            "message": "No se detectaron novedades durante los últimos siete días." if not changed and not coverage_errors else ("No hay novedades registradas; la cobertura fue parcial y no permite confirmar ausencia de novedades." if not changed else "Novedades registradas durante los últimos siete días."),
            "items": [{k: r.get(k) for k in ("id", "title", "summary", "url", "organization", "published_at", "last_change_at")} for r in weekly_items[:8]],
        })
    index = read_json(SITE / "reportes/index.json", [])
    index = [item for item in index if item.get("report_id") != report_id]
    index.insert(0, summary)
    atomic_json(SITE / "reportes/index.json", index[:120])
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "TechScope Chile · Reportes"
    ET.SubElement(channel, "description").text = "Reportes automáticos sobre tecnología, regulación y economía digital de Chile."
    ET.SubElement(channel, "link").text = "./"
    ET.SubElement(channel, "lastBuildDate").text = generated_local.strftime("%a, %d %b %Y %H:%M:%S %z")
    for item in index[:30]:
        entry = ET.SubElement(channel, "item")
        ET.SubElement(entry, "title").text = f"{item.get('title', 'Reporte')} · {item.get('generated_at', '')}"
        ET.SubElement(entry, "link").text = item.get("markdown_url", "")
        ET.SubElement(entry, "guid", isPermaLink="false").text = item.get("report_id", "")
        ET.SubElement(entry, "description").text = f"{item.get('item_count', 0)} novedades · cobertura {item.get('coverage', 'no declarada')}"
        item_time = parse_instant(item.get("generated_at"))
        ET.SubElement(entry, "pubDate").text = item_time.astimezone(ZoneInfo(timezone_name)).strftime("%a, %d %b %Y %H:%M:%S %z") if item_time else ""
    atomic_text(SITE / "feed.xml", ET.tostring(rss, encoding="unicode", xml_declaration=True))
    state["report_cursors"][cursor_key] = iso(now)
    atomic_json(DATA / "state.json", state)
    return summary

