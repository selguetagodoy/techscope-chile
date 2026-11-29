from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, date

from .common import FetchError, clean_html, get_url, make_record


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value or "")
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").lower()


def _validate_watch_item(item: dict) -> tuple[str, str, str, str]:
    number = str(item.get("number", "")).strip()
    published = str(item.get("publication_date", "")).strip()
    title_contains = str(item.get("title_contains", "")).strip()
    law_id = str(item.get("law_id", "")).strip()
    if not re.fullmatch(r"\d{1,8}", number):
        raise FetchError("BCN datos abiertos: número de norma inválido en configuración")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", published):
        raise FetchError("BCN datos abiertos: fecha de publicación inválida en configuración")
    try:
        date.fromisoformat(published)
    except ValueError as exc:
        raise FetchError("BCN datos abiertos: fecha de publicación inválida en configuración") from exc
    if not title_contains or not re.fullmatch(r"[\w\s.,°º/-]+", title_contains, flags=re.UNICODE):
        raise FetchError("BCN datos abiertos: texto de título inválido en configuración")
    if law_id and not re.fullmatch(r"\d{1,12}", law_id):
        raise FetchError("BCN datos abiertos: idNorma inválido en configuración")
    return number, published, title_contains, law_id


def _query(items: list[tuple[str, str, str, str]]) -> str:
    clauses = [
        f'(STR(?number) = "{number}" && STR(?published) = "{published}")'
        for number, published, _title, _law_id in items
    ]
    return (
        "PREFIX bcnnorms: <http://datos.bcn.cl/ontologies/bcn-norms#>\n"
        "PREFIX dc: <http://purl.org/dc/elements/1.1/>\n"
        "SELECT DISTINCT ?norma ?number ?title ?published WHERE {\n"
        "  ?norma bcnnorms:hasNumber ?number ; dc:title ?title ; "
        "bcnnorms:publishDate ?published .\n"
        f"  FILTER ({' || '.join(clauses)})\n"
        '  FILTER (!CONTAINS(STR(?norma), "@"))\n'
        "} ORDER BY ?number LIMIT 500"
    )


def _leychile_record(
    item: tuple[str, str, str, str],
    source: dict,
    state: dict,
    records: list[dict],
    sparql_match: dict | None = None,
) -> dict | None:
    number, published, title_contains, law_id = item
    if not law_id:
        return None

    template = source.get(
        "leychile_json_url",
        "https://servicios-leychile.bcn.cl/Navegar/get_norma_json?idNorma={law_id}",
    )
    url = template.format(law_id=law_id)
    external_id = f"{number}-{published}"
    body, response = get_url(url, state, f"{source['id']}:leychile:{law_id}")
    if body is None:
        if any(
            row.get("source_id") == source["id"] and row.get("external_id") == external_id
            for row in records
        ):
            return None
        raise FetchError(f"BCN LeyChile: respuesta 304 sin registro previo para idNorma {law_id}")

    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FetchError(f"BCN LeyChile: JSON inválido para idNorma {law_id}: {exc}") from exc

    metadata = payload.get("metadatos")
    if not isinstance(metadata, dict):
        raise FetchError(f"BCN LeyChile: faltan metadatos para idNorma {law_id}")
    if str(metadata.get("id_norma", "")) != law_id:
        raise FetchError(f"BCN LeyChile: idNorma no coincide para {law_id}")

    actual_date = str(metadata.get("fecha_publicacion", ""))[:10]
    if actual_date != published:
        raise FetchError(
            f"BCN LeyChile: fecha de publicación {actual_date or 'ausente'} no coincide "
            f"con la fecha configurada {published} para idNorma {law_id}"
        )

    title = " ".join(str(metadata.get("titulo_norma", "")).split())
    if not title or _fold(title_contains) not in _fold(title):
        raise FetchError(f"BCN LeyChile: título oficial no coincide para idNorma {law_id}")

    official_numbers = metadata.get("tipos_numeros") or []
    digits = lambda value: "".join(character for character in str(value or "") if character.isdigit())
    if not any(digits(row.get("numero")) == number for row in official_numbers if isinstance(row, dict)):
        raise FetchError(f"BCN LeyChile: número oficial no coincide con {number} para idNorma {law_id}")

    instrument = next((row for row in official_numbers if isinstance(row, dict)), {})
    instrument_type = " ".join(str(instrument.get("descripcion", "")).split())
    instrument_number = " ".join(str(instrument.get("numero", "")).split())
    authorities = metadata.get("organismos") or []
    authority = "; ".join(" ".join(str(value).split()) for value in authorities if str(value).strip())
    validity = metadata.get("vigencia") or {}
    validity_start = str(validity.get("inicio_vigencia", "")).strip()
    promulgation = str(metadata.get("fecha_promulgacion", "")).strip()

    sections = payload.get("html") or []
    body_html = " ".join(
        str(section.get("t", ""))
        for section in sections
        if isinstance(section, dict) and section.get("t")
    )
    excerpt = clean_html(body_html)[:300]
    details = [
        f"{instrument_type} N° {instrument_number}.".strip(),
        f"Autoridad: {authority}." if authority else "",
        f"Promulgación: {promulgation}." if promulgation else "",
        f"Publicación en el Diario Oficial: {actual_date}.",
        f"Vigencia informada por BCN desde {validity_start}." if validity_start else "",
        f"Texto: {excerpt}" if excerpt else "",
    ]
    summary = " ".join(value for value in details if value)

    record = make_record(
        source=source,
        external_id=external_id,
        title=title,
        url=f"https://www.bcn.cl/leychile/navegar?idNorma={law_id}",
        summary=summary,
        published_at=actual_date,
        organization=authority or "Biblioteca del Congreso Nacional · LeyChile",
        record_type="norma",
        status="Derogado según metadatos BCN" if metadata.get("derogado") is True else "No derogado según metadatos BCN",
        extra={
            "official_identifier": instrument_number or number,
            "instrument_type": instrument_type,
            "authority": authority,
            "promulgation_date": promulgation,
            "validity_start": validity_start,
            "bcn_derogado": bool(metadata.get("derogado")),
            "publication_date_basis": "Fecha de publicación del Diario Oficial informada en los metadatos oficiales de BCN LeyChile",
            "bcn_lawchile_service_url": response.url,
            "bcn_norma_id": law_id,
            "bcn_resource_uri": (sparql_match or {}).get("uri", ""),
            "bcn_publication_date": actual_date,
            "retrieved_from": (sparql_match or {}).get("retrieved_from", response.url),
        },
    )
    return record


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    watch = source.get("watch_norms", []) + source.get("lawchile_watch_norms", [])
    if not watch:
        raise FetchError("BCN: no hay normas configuradas para seguimiento")
    items = [_validate_watch_item(item) for item in watch]
    body, response = get_url(
        source["url"],
        state,
        source["id"] + ":sparql",
        params={"query": _query(items), "format": "application/sparql-results+json"},
    )

    if body is None:
        bindings = []
    else:
        try:
            bindings = json.loads(body).get("results", {}).get("bindings", [])
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError) as exc:
            raise FetchError(f"BCN datos abiertos: respuesta SPARQL JSON inválida: {exc}") from exc

    candidates: dict[tuple[str, str], list[dict]] = {}
    for binding in bindings:
        try:
            number = str(binding["number"]["value"]).strip()
            title = " ".join(str(binding["title"]["value"]).split())
            published = str(binding["published"]["value"])[:10]
            uri = str(binding["norma"]["value"])
        except (KeyError, TypeError):
            continue
        candidates.setdefault((number, published), []).append(
            {"title": title, "published": published, "uri": uri, "retrieved_from": response.url}
        )

    output = []
    missing = []
    for item in items:
        number, published, title_contains, law_id = item
        matches = [
            row for row in candidates.get((number, published), [])
            if "@" not in row["uri"] and _fold(title_contains) in _fold(row["title"])
        ]
        match = sorted(matches, key=lambda row: row["uri"])[0] if matches else None

        # LeyChile fills gaps in BCN Linked Open Data and supplies verified
        # issuer, instrument type, promulgation, publication and validity dates.
        if law_id:
            record = _leychile_record(item, source, state, records, match)
            if record:
                output.append(record)
            continue

        if not match:
            missing.append(f"{number} ({published})")
            continue
        record = make_record(
            source=source,
            external_id=f"{number}-{published}",
            title=match["title"],
            url=match["uri"],
            summary=f"Norma BCN {number}. Publicada el {published}. Registro consultado en el conjunto oficial de datos abiertos de la Biblioteca del Congreso Nacional.",
            published_at=published,
            organization="Biblioteca del Congreso Nacional · Datos abiertos",
            record_type="norma",
            status="norma identificada en datos abiertos BCN",
            extra={
                "official_identifier": number,
                "publication_date_basis": "Fecha de publicación informada por BCN Linked Open Data",
                "bcn_resource_uri": match["uri"],
                "bcn_publication_date": published,
                "retrieved_from": response.url,
            },
        )
        if record:
            output.append(record)

    if missing:
        raise FetchError(
            "BCN datos abiertos: no se encontraron resultados con número, fecha y título verificados para "
            + ", ".join(missing)
        )
    return output
