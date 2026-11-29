from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, date

from .common import FetchError, get_url, make_record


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


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    watch = source.get("watch_norms", [])
    if not watch:
        raise FetchError("BCN datos abiertos: no hay normas configuradas para seguimiento")
    items = [_validate_watch_item(item) for item in watch]
    body, response = get_url(
        source["url"],
        state,
        source["id"] + ":sparql",
        params={"query": _query(items), "format": "application/sparql-results+json"},
    )
    if body is None:
        return []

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
            {"title": title, "published": published, "uri": uri}
        )

    output = []
    missing = []
    for number, published, title_contains, law_id in items:
        matches = [
            row for row in candidates.get((number, published), [])
            if "@" not in row["uri"] and _fold(title_contains) in _fold(row["title"])
        ]
        if not matches:
            missing.append(f"{number} ({published})")
            continue
        # Stable URI and exact publication date disambiguate BCN's dated versions.
        match = sorted(matches, key=lambda row: row["uri"])[0]
        title = match["title"]
        record = make_record(
            source=source,
            external_id=f"{number}-{published}",
            title=title,
            url=f"https://www.bcn.cl/leychile/navegar?idNorma={law_id}" if law_id else match["uri"],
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
