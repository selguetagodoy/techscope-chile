from __future__ import annotations

from datetime import datetime

from lxml import etree

from .common import FetchError, find_xml_value, get_url, local_name, make_record, xml_text


def _publication_metadata(root):
    """Read publication and promulgation dates from BCN XML attributes."""
    identifier = next((node for node in root.iter() if local_name(node) == "identificador"), None)
    publication_date = (identifier.get("fechaPublicacion") if identifier is not None else None)
    promulgation_date = (identifier.get("fechaPromulgacion") if identifier is not None else None)
    version_node = next((node for node in root.iter() if local_name(node) == "encabezado"), None)
    version_date = root.get("fechaVersion") or (version_node.get("fechaVersion") if version_node is not None else None)
    if not publication_date:
        publication_date = find_xml_value(root, {"fechapublicacion"})
    return {
        "publication_date": publication_date,
        "promulgation_date": promulgation_date,
        "version_date": version_date,
        "repeal_status": root.get("derogado"),
        "publication_date_basis": "Atributo fechaPublicacion del elemento Identificador BCN" if publication_date else "Fecha de publicación no informada por el XML BCN",
    }


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    output = []
    for law_id in source.get("watch_law_ids", []):
        url = source["url"].format(law_id=law_id)
        body, response = get_url(url, state, f"{source['id']}:{law_id}")
        if body is None:
            continue
        try:
            root = etree.fromstring(body)
        except etree.XMLSyntaxError as exc:
            raise FetchError(f"Texto XML BCN inválido para norma {law_id}: {exc}") from exc
        identifier = find_xml_value(root, {"identificador"}) or ""
        metadata_node = next((node for node in root.iter() if local_name(node) == "metadatos"), root)
        meta_text = xml_text(metadata_node)
        title = find_xml_value(root, {"titulonorma", "titulo", "nombre"}) or meta_text[:500]
        if not title:
            title = f"Texto legal BCN · norma {law_id}"
        dates = _publication_metadata(root)
        body_parts = [xml_text(node) for node in root.iter() if local_name(node) == "estructurafuncional"]
        body_text = " ".join(part for part in body_parts if part) or meta_text
        record = make_record(
            source=source,
            external_id=law_id,
            title=title,
            url=f"https://www.bcn.cl/leychile/navegar?idNorma={law_id}",
            summary=body_text[:650],
            published_at=dates["publication_date"],
            organization="Biblioteca del Congreso Nacional · LeyChile",
            record_type="norma",
            status="texto legal consultado",
            extra={
                "law_id": law_id,
                "official_identifier": identifier,
                "version_url": url,
                "version_date": dates["version_date"],
                "promulgated_at": dates["promulgation_date"],
                "publication_date_basis": dates["publication_date_basis"],
                "repeal_status": dates["repeal_status"],
                "retrieved_from": response.url,
            },
        )
        if record:
            output.append(record)
    return output
