from __future__ import annotations

import json
from datetime import datetime

from .common import FetchError, get_url, make_record


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    body, _ = get_url(source["url"], state, source["id"])
    if body is None:
        return []
    try:
        data = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FetchError(f"Respuesta JSON ANCI inválida: {exc}") from exc
    items = data.get("items")
    if not isinstance(items, list):
        raise FetchError("La respuesta ANCI no contiene el arreglo 'items'.")
    output = []
    for item in items:
        title = item.get("title")
        url = item.get("url") or item.get("file")
        if url and url.startswith("http://anci.gob.cl/"):
            url = "https://" + url[len("http://"):]
        if not url:
            continue
        related = item.get("related_files") or []
        summary = item.get("body") or item.get("description") or ""
        record = make_record(
            source=source,
            external_id=url,
            title=title,
            url=url,
            summary=summary,
            published_at=item.get("date"),
            organization="Agencia Nacional de Ciberseguridad",
            record_type="noticia",
            extra={
                "publisher_category": item.get("category"),
                "source_tags": item.get("tags") or [],
                "related_documents": [f.get("file") for f in related if f.get("file")],
            },
        )
        if record:
            output.append(record)
    return output

