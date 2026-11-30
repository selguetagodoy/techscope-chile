"""Keep the public homepage payload compact and reader-facing."""
from zoneinfo import ZoneInfo
import json
from .storage import read_json, atomic_text


def build_home(site, records, now, timezone_name):
    path = site / "data/home.json"
    previous = read_json(path, {}) or {}
    status = read_json(site / "data/source_status.json", {}) or {}
    rows = status.get("sources", [])
    active = sum(1 for row in rows if row.get("status") == "active")
    manual = sum(1 for row in rows if row.get("status") == "manual")
    state = "active" if rows and active == len(rows) else ("manual" if not rows or manual == len(rows) else "partial")
    keys = []
    for row in (previous.get("keys") or [])[:5]:
        summary = str(row.get("summary") or "").strip()
        from .editorial import editorial_excerpt
        summary, _ = editorial_excerpt(summary, 220)
        keys.append({
            key: value for key, value in {
                "id": row.get("id"),
                "title": row.get("title"),
                "summary": summary,
                "url": row.get("url"),
                "detail_url": row.get("detail_url"),
                "organization": row.get("organization"),
                "published_at": row.get("published_at"),
                "record_type": row.get("record_type"),
            }.items() if value is not None
        })
    home = {
        "schema": 1,
        "generated_at": status.get("generated_at") or previous.get("generated_at") or now.astimezone(ZoneInfo(timezone_name)).isoformat(),
        "headline": "La agenda digital de Chile",
        "dek": "Normas, dictámenes, consultas y publicaciones recientes sobre regulación digital en Chile.",
        "keys": keys,
        "source_health": {"state": state, "available": active, "total": len(rows)},
    }
    from .editorial_home import media_rows
    local = now.astimezone(ZoneInfo(timezone_name))
    home["media"] = [
        {key: row.get(key) for key in ("id", "title", "organization", "published_at", "url", "editorial_status")}
        for row in media_rows(records, local)
    ]
    if (site / "index.html").exists():
        from .editorial_home import update_home
        weekly = read_json(site / "data/weekly.json", {}) or {}
        events = read_json(site / "data/events.json", {}) or {}
        calendar = read_json(site / "data/regulatory-calendar.json", {}) or {}
        extra = read_json(site / "data/monthly-events.json", {}) or {}
        confirmed = [r for r in extra.get("items", []) if r.get("date") and r.get("status") in {"Confirmado","Programado","Plazo legal"} and r.get("priority")=="alta"]
        update_home(site, records, weekly.get("items", []), events.get("items", []), calendar.get("items", []) + confirmed, local)
    atomic_text(path, json.dumps(home, ensure_ascii=False, separators=(",", ":")))
    return home
