from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urljoin

from lxml import html

from .common import get_url, make_record
from ..editorial import rejection

DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{4})\b")


def _iso_day(raw: str):
    match = DATE_RE.search(raw or "")
    if not match:
        return None
    day, month, year = map(int, re.split(r"[/-]", match.group(1)))
    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    body, response = get_url(source["url"], state, f"{source['id']}:index")
    if body is None:
        return []
    doc = html.fromstring(body)
    output, seen = [], set()
    for anchor in doc.xpath("//a[@href]"):
        title = " ".join(" ".join(anchor.itertext()).split())
        href = urljoin(response.url, anchor.get("href", ""))
        normalized = f"{title} {href}".casefold()
        if not title or not any(term in normalized for term in ("consulta", "participacion-ciudadana", "participación ciudadana")):
            continue
        if href in seen:
            continue
        seen.add(href)
        context = anchor
        for _ in range(4):
            parent = context.getparent()
            if parent is None:
                break
            text = " ".join(" ".join(parent.itertext()).split())
            if 50 <= len(text) <= 1800:
                context = parent
                if parent.tag.lower() in {"article", "li", "tr"}:
                    break
            else:
                break
        summary = " ".join(" ".join(context.itertext()).split())[:650]
        deadline = None
        for match in DATE_RE.finditer(summary):
            prefix = summary[max(0, match.start() - 80):match.start()].casefold()
            if re.search(r"hasta|plazo|cierre|vence|observaciones|fecha l[ií]mite", prefix):
                deadline = match.group(1)
        event_date = _iso_day(deadline) if deadline else None
        state_label = "abierta" if event_date and event_date >= now.date().isoformat() else "publicada"
        record = make_record(
            source=source, external_id=href, title=title[:450], url=href,
            summary=summary or "Consulta pública publicada por SUBTEL; revisar plazo y antecedentes en el original.",
            published_at=None, organization="SUBTEL", record_type="consulta", status=state_label,
            extra={"event_date": event_date, "event_type": "consulta pública", "consultation_status": state_label},
        )
        if record and not rejection(record):
            output.append(record)
    return output
