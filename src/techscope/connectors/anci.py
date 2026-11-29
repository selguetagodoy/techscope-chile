"""Read ANCI publications from its documented public JSON API, not the HTML index."""
from __future__ import annotations

import json
import math
from datetime import datetime
from urllib.parse import urljoin, urlsplit, urlunsplit

from .common import FetchError, get_url, make_record


def _official_https(url: str, base: str) -> str:
    resolved = urljoin(base, str(url or "").strip())
    parts = urlsplit(resolved)
    host = (parts.hostname or "").lower()
    if host not in {"anci.gob.cl", "www.anci.gob.cl", "csirt.gob.cl", "www.csirt.gob.cl"}:
        return ""
    return urlunsplit(("https", parts.netloc, parts.path, parts.query, ""))


def _api_item(item: dict, source: dict):
    title = " ".join(str(item.get("title") or "").split())
    href = _official_https(item.get("url"), "https://anci.gob.cl/")
    published = item.get("date")
    if not title or not href or not published:
        return None
    attachments = []
    for related in item.get("related_files") or []:
        file_url = _official_https(related.get("url") or related.get("file") or related.get("path"), "https://anci.gob.cl/")
        if file_url:
            attachments.append({"title": " ".join(str(related.get("title") or related.get("name") or "Documento relacionado").split()), "url": file_url})
    related_links = []
    for related in item.get("related_links") or []:
        link_url = _official_https(related.get("url") or related.get("href"), "https://anci.gob.cl/")
        if link_url:
            related_links.append({"title": " ".join(str(related.get("title") or related.get("name") or "Enlace relacionado").split()), "url": link_url})
    # ANCI's public API exposes a plain-text body; retain only a short factual excerpt and direct attribution.
    summary = " ".join(str(item.get("body") or item.get("description") or "").split())[:620]
    return make_record(
        source=source,
        external_id=href,
        title=title,
        url=href,
        summary=summary,
        published_at=published,
        organization="Agencia Nacional de Ciberseguridad",
        record_type="noticia",
        status="publicación institucional",
        extra={
            "api_category": item.get("category"),
            "api_tags": item.get("tags") or [],
            "attachments": attachments,
            "related_links": related_links,
            "api_license": "CC BY-SA 4.0",
            "api_source_url": "https://anci.gob.cl/api/v1/docs/",
        },
    )


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    page_size = max(1, min(100, int(source.get("page_size", 100))))
    max_pages = max(1, int(source.get("max_pages", 5)))
    output = []
    total_pages = None
    unchanged = False
    for page in range(1, max_pages + 1):
        body, response = get_url(
            source["url"],
            state,
            f"{source['id']}:api-news:{page}",
            params={"page": page, "page_size": page_size},
        )
        if body is None:
            if response.status_code == 304:
                unchanged = True
                break
            continue
        try:
            payload = json.loads(body)
        except (TypeError, json.JSONDecodeError) as exc:
            raise FetchError(f"Respuesta JSON inválida en API pública ANCI (página {page})") from exc
        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise FetchError(f"Esquema inesperado en API pública ANCI (página {page})")
        try:
            total_pages = max(1, math.ceil(int(payload.get("count", len(items))) / page_size))
        except (TypeError, ValueError):
            total_pages = max_pages
        for item in items:
            if isinstance(item, dict):
                record = _api_item(item, source)
                if record:
                    output.append(record)
        if page >= min(max_pages, total_pages) or not items:
            break
    if not output and total_pages is None and not unchanged:
        raise FetchError("La API pública ANCI no devolvió publicaciones nuevas ni una página validada")
    return output
