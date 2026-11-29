"""Read public CSIRT alert metadata without technical indicators or payloads."""
from __future__ import annotations

import json
import re
from urllib.parse import urljoin, urlsplit

from .common import FetchError, get_url, make_record, parse_date


_CODE_RE = re.compile(r"^[A-Z]{3}\d{2}-\d{5}$")
_ALLOWED_HOSTS = {"anci.gob.cl", "www.anci.gob.cl", "csirt.gob.cl", "www.csirt.gob.cl"}


def _alert_url(item: dict) -> str | None:
    """Build the official detail URL from a validated public alert code."""
    code = str(item.get("code") or "").strip().upper()
    if _CODE_RE.fullmatch(code):
        return f"https://csirt.gob.cl/alertas/{code.lower()}/"

    candidate = item.get("url") or item.get("link")
    if not candidate:
        return None
    url = urljoin("https://csirt.gob.cl/", str(candidate))
    parts = urlsplit(url)
    if (
        parts.scheme == "https"
        and (parts.hostname or "").lower() in _ALLOWED_HOSTS
        and parts.path.startswith("/alertas/")
    ):
        return url
    return None


def parse_items(payload: dict, source: dict) -> list[dict]:
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise FetchError("Esquema inesperado en la API pública de alertas CSIRT")

    output = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        day = item.get("date") or item.get("published_at") or item.get("publication_date")
        url = _alert_url(item)
        if not isinstance(title, str) or not title.strip() or not parse_date(day) or not url:
            continue

        code = str(item.get("code") or "").strip()
        record = make_record(
            source=source,
            external_id=code or url,
            title=title.strip(),
            url=url,
            published_at=day,
            organization="CSIRT Nacional / Agencia Nacional de Ciberseguridad",
            record_type="alerta",
            status="publicación institucional",
            summary="Alerta pública de ciberseguridad. Consulte la ficha oficial para conocer las medidas recomendadas.",
            extra={
                "regulatory_sector": "ciberseguridad",
                "document_kind": "alerta técnica; no es norma",
                "api_source_url": source["url"],
            },
        )
        if record:
            output.append(record)

    if items and not output:
        raise FetchError("La API pública CSIRT no devolvió alertas con metadatos y enlaces verificables")
    return output


def fetch(source: dict, state: dict, now, records: list[dict]) -> list[dict]:
    page_size = max(1, min(100, int(source.get("page_size", 50))))
    max_pages = max(1, int(source.get("max_pages", 2)))
    output = []

    for page in range(1, max_pages + 1):
        body, response = get_url(
            source["url"],
            state,
            f"{source['id']}:api-alerts:{page}",
            params={"page": page, "page_size": page_size},
        )
        if body is None:
            if response.status_code == 304:
                break
            continue
        try:
            payload = json.loads(body)
        except (TypeError, json.JSONDecodeError) as exc:
            raise FetchError(f"Respuesta JSON inválida en la API pública CSIRT (página {page})") from exc

        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise FetchError(f"Esquema inesperado en la API pública CSIRT (página {page})")
        output.extend(parse_items(payload, source))
        if not items or len(items) < page_size:
            break

    return output
