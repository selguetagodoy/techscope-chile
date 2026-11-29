from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from .common import FetchError, find_xml_value, get_url, local_name, make_record, parse_date, xml_text
from lxml import etree


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    """Discover current-year messages and motions, then retain only digital-topic candidates."""
    base = source["url"].rstrip("/")
    year = now.year
    terms = [t.casefold() for t in source.get("terms", [])]
    output = []
    for method in ("retornarMensajesXAnno", "retornarMocionesXAnno"):
        url = f"{base}/{method}?prmAnno={year}"
        body, _ = get_url(url, state, f"{source['id']}:{method}:{year}")
        if body is None:
            continue
        try:
            root = etree.fromstring(body)
        except etree.XMLSyntaxError as exc:
            raise FetchError(f"Respuesta XML no válida en {method}: {exc}") from exc
        for item in root.iter():
            if local_name(item) != "proyectoley":
                continue
            bulletin = find_xml_value(item, {"numeroboletin", "boletin"})
            title = find_xml_value(item, {"nombre", "titulo", "materia"})
            if not bulletin or not title:
                continue
            initiative = find_xml_value(item, {"tipoiniciativa"})
            origin = find_xml_value(item, {"camaraorigen"})
            entered = find_xml_value(item, {"fechaingreso"})
            haystack = f"{title} {initiative or ''}".casefold()
            if not any(term in haystack for term in terms):
                continue
            number = bulletin.split("-")[0]
            detail_url = f"{base}/retornarProyectoLey?prmNumeroBoletin={quote(number)}"
            extra = {
                "bulletin": bulletin,
                "origin_chamber": origin,
                "initiative": initiative,
                "last_action": None,
                "status": "Ingreso registrado; tramitación por completar",
            }
            record = make_record(
                source=source,
                external_id=bulletin,
                title=title,
                url=detail_url,
                summary=f"{initiative or 'Proyecto de ley'}. Ingreso: {(entered or '')[:10]}. Cámara de origen: {origin or 'sin dato'}.",
                published_at=parse_date(entered),
                organization="Cámara de Diputadas y Diputados",
                record_type="proyecto",
                status="Ingreso registrado; tramitación por completar",
                extra=extra,
            )
            if record:
                output.append(record)
    return output

