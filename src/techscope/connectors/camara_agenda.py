from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import parse_qs, urljoin, urlsplit

from lxml import html

from .common import get_url, make_record

MONTHS = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
          "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
DATE_RE = re.compile(r"(?:LUNES|MARTES|MIERCOLES|JUEVES|VIERNES)?\s*,?\s*(\d{1,2})\s+DE\s+([A-ZÁÉÍÓÚÑ]+)\s+DE\s+(\d{4})", re.I)
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):[0-5]\d\b")


def _parse_day(text: str):
    match = DATE_RE.search(text or "")
    if not match:
        return None
    month_key = match.group(2).casefold().replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")
    month = MONTHS.get(month_key)
    if not month:
        return None
    try:
        return date(int(match.group(3)), month, int(match.group(1))).isoformat()
    except ValueError:
        return None


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    body, response = get_url(source["url"], state, f"{source['id']}:index")
    if body is None:
        return []
    doc = html.fromstring(body)
    week_links = {}
    for anchor in doc.xpath('//a[contains(@href,"citaciones_semana.aspx")]'):
        href = urljoin(response.url, anchor.get("href", ""))
        params = parse_qs(urlsplit(href).query)
        week = (params.get("prmSemana") or [None])[0]
        if week and re.fullmatch(r"\d{4}-\d{1,2}", week):
            week_links[week] = href
    output = []
    terms = [str(t).casefold() for t in source.get("terms", [])]
    for week, page_url in sorted(week_links.items(), reverse=True)[:int(source.get("weeks_to_scan", 3))]:
        page, page_response = get_url(page_url, state, f"{source['id']}:{week}")
        if page is None:
            continue
        page_doc = html.fromstring(page)
        current_day = None
        nodes = page_doc.xpath("//h1|//h2|//h3|//h4|//h5|//th|//tr")
        for node in nodes:
            text = " ".join(" ".join(node.itertext()).split())
            candidate_day = _parse_day(text)
            if candidate_day:
                current_day = candidate_day
                continue
            if getattr(node, "tag", "").lower() != "tr" or not current_day:
                continue
            cells = [" ".join(" ".join(c.itertext()).split()) for c in node.xpath("./th|./td")]
            if len(cells) < 4 or not any(TIME_RE.search(cell) for cell in cells):
                continue
            line = " · ".join(c for c in cells if c)
            normalized = line.casefold()
            if "suspendid" in normalized or (terms and not any(t in normalized for t in terms)):
                continue
            try:
                event_date = date.fromisoformat(current_day)
            except ValueError:
                continue
            if event_date < now.date():
                continue
            commission = cells[0] or "Comisión de la Cámara"
            time_text = TIME_RE.search(line)
            summary = line[:650]
            record = make_record(
                source=source, external_id=f"{week}:{current_day}:{commission}:{line[:120]}",
                title=f"Sesión de {commission}", url=page_response.url,
                summary=summary, published_at=current_day, organization="Cámara de Diputadas y Diputados",
                record_type="evento", status="programada",
                extra={"event_date": current_day, "start_time": time_text.group(0) if time_text else None,
                       "commission": commission, "venue": cells[2] if len(cells) > 2 else None,
                       "week_id": week, "event_type": "sesión de comisión"},
            )
            if record:
                output.append(record)
    return output
