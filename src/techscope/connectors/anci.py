"""Read ANCI's public API, with its public news index as a fallback."""
from __future__ import annotations

import json
import math
import re
from datetime import date, datetime
from urllib.parse import urljoin, urlsplit, urlunsplit

from lxml import html

from .common import FetchError, get_url, make_record
from ..editorial import normalized


MONTHS = {name: i + 1 for i, name in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
)}


def _official_https(url: str, base: str) -> str:
    resolved = urljoin(base, str(url or "").strip())
    parts = urlsplit(resolved)
    host = (parts.hostname or "").lower()
    if host not in {"anci.gob.cl", "www.anci.gob.cl", "csirt.gob.cl", "www.csirt.gob.cl"}:
        return ""
    return urlunsplit(("https", parts.netloc, parts.path, parts.query, ""))


def _publication_day(value: str) -> str | None:
    text = normalized(value)
    match = re.search(r"\b(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(20\d{2})\b", text)
    if not match:
        return None
    try:
        return date(int(match.group(3)), MONTHS[match.group(2)], int(match.group(1))).isoformat()
    except (KeyError, ValueError):
        return None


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


def _fetch_api(source: dict, state: dict) -> list[dict]:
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


def _html_records(body: bytes, base: str, source: dict, listing_url: str) -> list[dict]:
    doc = html.fromstring(body, parser=html.HTMLParser(encoding="utf-8"))
    cards = doc.xpath('//*[contains(concat(" ", normalize-space(@class), " "), " p-5 ")]')
    output = []
    for card in cards:
        titles = card.xpath(".//h2[1]")
        if not titles:
            continue
        title_node = titles[0]
        title = " ".join(" ".join(title_node.itertext()).split())
        anchors = title_node.xpath("ancestor::a[@href][1]")
        dates = card.xpath(".//time[1]")
        if not anchors or not dates:
            continue
        href = _official_https(anchors[0].get("href"), base)
        published = _publication_day(" ".join(" ".join(dates[0].itertext()).split()))
        if not title or not href or not published:
            continue
        summaries = card.xpath(".//h3[1]")
        summary = " ".join(" ".join(summaries[0].itertext()).split())[:620] if summaries else ""
        record = make_record(
            source=source,
            external_id=href,
            title=title,
            url=href,
            summary=summary,
            published_at=published,
            organization="Agencia Nacional de Ciberseguridad",
            record_type="noticia",
            status="publicación institucional",
            extra={"capture_method": "official_html_fallback", "listing_url": listing_url},
        )
        if record:
            output.append(record)
    return output


def _fetch_html_fallback(source: dict, state: dict) -> list[dict]:
    base_url = source.get("fallback_url")
    if not base_url:
        return []
    page_count = max(1, min(5, int(source.get("fallback_pages", 3))))
    output = {}
    for page in range(1, page_count + 1):
        listing_url = base_url if page == 1 else f"{base_url}{'&' if '?' in base_url else '?'}p={page}"
        try:
            body, response = get_url(listing_url, state, f"{source['id']}:html-news:{page}")
        except FetchError:
            if output:
                break
            raise
        if body is None:
            if response.status_code == 304:
                break
            continue
        page_records = _html_records(body, response.url, source, listing_url)
        if not page_records:
            if page == 1 and not output:
                raise FetchError("El índice HTML ANCI no expuso noticias fechadas reconocibles")
            break
        for record in page_records:
            output[record["id"]] = record
    return list(output.values())


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    try:
        return _fetch_api(source, state)
    except FetchError as api_error:
        if not source.get("fallback_url"):
            raise
        try:
            fallback = _fetch_html_fallback(source, state)
        except FetchError as fallback_error:
            raise FetchError(f"API ANCI: {api_error}; índice HTML: {fallback_error}") from fallback_error
        if fallback:
            return fallback
        raise FetchError(f"API ANCI: {api_error}; el índice HTML no devolvió noticias nuevas") from api_error
