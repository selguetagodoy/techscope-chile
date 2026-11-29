from __future__ import annotations

import re
from html.entities import name2codepoint
from datetime import datetime
from urllib.parse import quote

from lxml import etree, html

from .common import FetchError, get_url, local_name, make_record, parse_date, xml_text


def _from_xml(body: bytes, bulletin: str, url: str):
    def replace_entity(match):
        name = match.group(1).decode('ascii')
        if name in {'amp', 'lt', 'gt', 'quot', 'apos'} or name not in name2codepoint:
            return match.group(0)
        return ('&#%d;' % name2codepoint[name]).encode('ascii')
    body = re.sub(rb'&([A-Za-z][A-Za-z0-9]+);', replace_entity, body)
    root = etree.fromstring(body)
    vals = {}
    for node in root.iter():
        name = local_name(node)
        text = xml_text(node)
        if text and name not in vals:
            vals[name] = text
    title = next((v for k, v in vals.items() if any(x in k for x in ("titulo", "nombreproyecto", "materia"))), None)
    date = next((v for k, v in vals.items() if "fechaingreso" in k), None)
    status = next((v for k, v in vals.items() if any(x in k for x in ("etapa", "estado"))), None)
    urgency = next((v for k, v in vals.items() if "urgencia" in k), None)
    actions = [v for k, v in vals.items() if any(x in k for x in ("tramite", "actuacion", "movimiento"))]
    return title, date, status, urgency, (actions[-1] if actions else None)


def _from_html(body: bytes, bulletin: str, url: str):
    doc = html.fromstring(body)
    text = " ".join(" ".join(doc.itertext()).split())
    title = None
    last_action = None
    for row in doc.xpath("//table//tr"):
        cells = [" ".join(" ".join(c.itertext()).split()) for c in row.xpath("./th|./td")]
        if cells and bulletin.split("-")[0] in cells[0]:
            title = next((c for c in cells[1:] if c and bulletin.split("-")[0] not in c), None)
            if cells:
                last_action = " · ".join(cells[-4:])
    if not title:
        for node in doc.xpath("//h1|//h2|//h3|//strong"):
            candidate = " ".join(" ".join(node.itertext()).split())
            if candidate and not any(x in candidate.lower() for x in ("tramitación de proyectos", "búsqueda por", "las cifras")):
                title = candidate
                break
    title = title or f"Proyecto de ley · boletín {bulletin}"
    status_match = re.search(r"(En tramitación|Archivado|Aprobado|Rechazado|Retirado)", text, re.I)
    urgency_match = re.search(r"(simple|suma|discusión inmediata) urgencia", text, re.I)
    dates = re.findall(r"\b\d{2}/\d{2}/\d{4}\b", text)
    return title, (dates[-1] if dates else None), status_match.group(1) if status_match else None, urgency_match.group(0) if urgency_match else None, last_action


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    watched = list(source.get("watch_bulletins", []))
    discovered = [r.get("bulletin") for r in records if r.get("record_type") == "proyecto" and r.get("bulletin")]
    for bulletin in discovered[:12]:
        if bulletin not in watched:
            watched.append(bulletin)
    output = []; consulted=0; unavailable=0; unchanged=0
    for bulletin in watched:
        # The official service also accepts the numeric part of a bulletin.
        # Preserve the full bulletin in all public identifiers.
        variants = [str(bulletin).split("-")[0], str(bulletin)]
        body = None
        response = None
        for variant in dict.fromkeys(variants):
            url = source["url"].format(bulletin=quote(variant, safe="-"))
            body, response = get_url(url, state, f"{source['id']}:{bulletin}:{variant}")
            if body is None:
                unchanged += 1
                break
            if b"No existe el n" not in body:
                break
        if body is None:
            continue
        consulted+=1
        if b"No existe el n" in body:
            unavailable+=1
            continue
        try:
            if b"<html" in body[:1000].lower() or b"<!doctype" in body[:1000].lower():
                title, date, status, urgency, action = _from_html(body, bulletin, response.url)
            else:
                title, date, status, urgency, action = _from_xml(body, bulletin, response.url)
        except (etree.XMLSyntaxError, ValueError) as exc:
            raise FetchError(f"Respuesta de tramitación inválida para {bulletin}: {exc}") from exc
        if not title or title.startswith("Proyecto de ley · boletín"):
            unavailable += 1
            continue
        extra = {
            "bulletin": bulletin,
            "stage": status,
            "urgency": urgency,
            "last_action": action,
            "official_tramitacion_url": response.url,
        }
        record = make_record(
            source=source,
            external_id=bulletin,
            title=title,
            url=response.url,
            summary=" · ".join(x for x in (status, urgency, action) if x) or "Registro de tramitación consultado en el portal del Senado.",
            published_at=parse_date(date),
            organization="Senado de Chile",
            record_type="proyecto",
            status=status,
            extra=extra,
        )
        if record:
            output.append(record)
    if consulted and unavailable==consulted and not unchanged:
        raise FetchError("El servicio del Senado no devolvió expedientes para los boletines consultados.")
    return output

