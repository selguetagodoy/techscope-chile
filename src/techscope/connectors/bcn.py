from __future__ import annotations

from datetime import datetime

from lxml import etree

from .common import FetchError, find_xml_value, get_url, local_name, make_record, xml_text


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    output = []
    for law_id in source.get("watch_law_ids", []):
        url = source["url"].format(law_id=law_id)
        body, _ = get_url(url, state, f"{source['id']}:{law_id}")
        if body is None:
            continue
        try:
            root = etree.fromstring(body)
        except etree.XMLSyntaxError as exc:
            raise FetchError(f"Texto XML BCN inválido para norma {law_id}: {exc}") from exc
        identifier = find_xml_value(root, {"identificador"}) or ""
        metadata = next((node for node in root.iter() if local_name(node) == "metadatos"), root)
        meta_text = " ".join(" ".join(metadata.itertext()).split())
        title = find_xml_value(root, {"titulo", "nombre"}) or meta_text[:500]
        if not title:
            title = f"Texto legal BCN · norma {law_id}"
        published = find_xml_value(root, {"fechapublicacion", "fecha"})
        body_text = find_xml_value(root, {"estructurasfuncionales"}) or meta_text
        record = make_record(
            source=source,
            external_id=law_id,
            title=title,
            url=f"https://www.bcn.cl/leychile/navegar?idNorma={law_id}",
            summary=body_text[:650],
            published_at=published,
            organization="Biblioteca del Congreso Nacional · LeyChile",
            record_type="norma",
            status="texto legal consultado",
            extra={"law_id": law_id, "official_identifier": identifier, "version_url": url},
        )
        if record:
            output.append(record)
    return output

