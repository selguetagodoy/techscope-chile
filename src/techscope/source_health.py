"""Expose only the three reader-facing source coverage states."""
from datetime import datetime, timedelta, timezone
import re

def _instant(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None

def _state(row, now):
    if row.get("status") == "unconfigured":
        return "manual"
    if row.get("status") != "ok":
        return "partial"
    last = _instant(row.get("last_success_at"))
    interval = max(1, int(row.get("frequency_hours") or 24))
    age_limit = timedelta(hours=max(2 * interval, 6))
    return "active" if last and now - last <= age_limit else "partial"

def _diagnostic_code(row):
    error = str(row.get("error") or "").lower()
    if row.get("status") == "unconfigured":
        return "access_required"
    if row.get("status") != "error":
        return None
    if re.search(r"\\b(?:401|403)\\b", error):
        return "access_restricted"
    if any(token in error for token in ("timed out", "timeout", "readtimeout", "connecttimeout")):
        return "timeout"
    if re.search(r"\\b50[0-9]\\b", error):
        return "upstream_error"
    if re.search(r"\\b429\\b", error):
        return "rate_limited"
    return "capture_failed"


def public_source_status(status):
    now = datetime.now(timezone.utc)
    rows = []
    for row in status.get("sources", []):
        public_row = {
            key: row.get(key)
            for key in ("id", "name", "url", "frequency_hours", "last_success_at")
            if key in row
        }
        public_row["status"] = _state(row, now)
        public_row["diagnostic_code"] = _diagnostic_code(row)
        rows.append(public_row)
    overall = "active" if rows and all(x["status"] == "active" for x in rows) else ("manual" if not rows or all(x["status"] == "manual" for x in rows) else "partial")
    return {
        "generated_at": status.get("generated_at"),
        "timezone": status.get("timezone"),
        "overall": overall,
        "sources": rows,
    }
