from __future__ import annotations

import hashlib
import html
import random
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import requests
from lxml import etree, html as lxml_html

USER_AGENT = "TechScopeChile/0.1 (+https://github.com/; public information index)"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": USER_AGENT, "Accept": "application/xml,application/json,text/html,application/rss+xml,*/*;q=0.8"})


class FetchError(RuntimeError):
    pass


def get_url(url: str, state: dict, cache_key: str, *, timeout=(8, 25), params=None, accept=None):
    """GET with conditional headers and bounded retries; returns (body, response)."""
    cache = state.setdefault("http", {}).setdefault(cache_key, {})
    headers = {"Accept":accept} if accept else {}
    if cache.get("etag"):
        headers["If-None-Match"] = cache["etag"]
    if cache.get("last_modified"):
        headers["If-Modified-Since"] = cache["last_modified"]
    for attempt in range(3):
        try:
            response = SESSION.get(url, headers=headers, params=params, timeout=timeout)
            if response.status_code == 304:
                return None, response
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == 2:
                    response.raise_for_status()
                wait = response.headers.get("Retry-After", "")
                try:
                    delay = min(8, max(1, int(wait)))
                except ValueError:
                    delay = min(8, 2 ** attempt) + random.uniform(0, 0.35)
                time.sleep(delay)
                continue
            response.raise_for_status()
            if response.headers.get("ETag"):
                cache["etag"] = response.headers["ETag"]
            if response.headers.get("Last-Modified"):
                cache["last_modified"] = response.headers["Last-Modified"]
            return response.content, response
        except requests.RequestException as exc:
            response = getattr(exc, "response", None)
            status = getattr(response, "status_code", None)
            if status is not None and 400 <= status < 500 and status != 429:
                raise FetchError(f"GET {url}: HTTP {status}; no se reintenta") from exc
            if attempt == 2:
                safe_error = re.sub(r"(?i)(ticket|token|api[_-]?key)=([^&\s]+)", r"\1=[REDACTED]", str(exc))
                raise FetchError(f"GET {url}: {safe_error}") from exc
            time.sleep(min(8, 2 ** attempt) + random.uniform(0, 0.35))
    raise FetchError(f"No se pudo consultar {url}")


def local_name(node) -> str:
    try:
        return etree.QName(node).localname.lower()
    except (TypeError, ValueError):
        return str(getattr(node, "tag", "")).lower()


def xml_text(node) -> str:
    return " ".join(" ".join(node.itertext()).split())


def clean_html(value: str | None) -> str:
    if not value:
        return ""
    try:
        node = lxml_html.fragment_fromstring(value, create_parent="div")
        text = " ".join(" ".join(node.itertext()).split())
    except (ValueError, TypeError):
        text = re.sub(r"<[^>]+>", " ", value)
    return html.unescape(text).strip()


def parse_date(value) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    # Date-only values represent local calendar days in source documents. Use
    # midday UTC so America/Santiago displays the same calendar date year-round.
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        try:
            dt = datetime.fromisoformat(raw).replace(hour=12, tzinfo=timezone.utc)
            return dt.isoformat(timespec="seconds").replace("+00:00", "Z")
        except ValueError:
            return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(raw)
        except (TypeError, ValueError, OverflowError):
            for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y%m%d"):
                try:
                    dt = datetime.strptime(raw[:10], fmt).replace(hour=12)
                    break
                except ValueError:
                    dt = None
            if dt is None:
                return raw[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", raw) else None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def canonical_url(url: str | None, base: str | None = None) -> str:
    if not url:
        return ""
    if base:
        url = urljoin(base, url.strip())
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}]
    return urlunsplit((parts.scheme or "https", parts.netloc, parts.path, urlencode(query, doseq=True), ""))


def classify(text: str) -> tuple[list[str], list[str]]:
    folded = " ".join((text or "").lower().split())
    rules = {
        "c01": ["telecom", "internet", "fibra", "5g", "conectividad", "satélite", "satelital", "centro de datos", "data center", "cloud", "nube", "antena", "espectro"],
        "c02": ["gobierno digital", "interoperabilidad", "claveúnica", "clave unica", "firma electrónica", "identidad digital", "trámite digital", "datos abiertos", "compra pública"],
        "c03": ["datos personales", "protección de datos", "ciberseguridad", "seguridad digital", "incidente de ciberseguridad", "agencia nacional de ciberseguridad", "transferencia internacional"],
        "c04": ["inteligencia artificial", "sistemas de ia", "algoritmo", "aprendizaje automático", "machine learning", "robótica", "internet de las cosas", "blockchain"],
        "c05": ["plataforma digital", "redes sociales", "comercio electrónico", "e-commerce", "consumidor digital", "propiedad intelectual", "derechos digitales", "contenido en línea"],
        "c06": ["fintech", "finanzas abiertas", "open finance", "medio de pago", "sistema de pago", "criptoactivo", "moneda digital"],
        "c07": ["software", "innovación", "investigación y desarrollo", "i+d", "patente", "empleo tecnológico", "transformación digital empresarial"],
        "c08": ["economía digital", "tributación digital", "comercio digital", "servicios digitales", "competencia digital", "datos transfronterizos"],
    }
    found = [cid for cid, terms in rules.items() if any(term in folded for term in terms)]
    tags = sorted({term for cid in found for term in rules[cid] if term in folded})
    return found, tags


def make_record(*, source, external_id, title, url, summary="", published_at=None,
                organization=None, record_type="documento", status=None, extra=None):
    title = " ".join((title or "").split())
    url = canonical_url(url)
    summary = " ".join((summary or "").split())[:700]
    if not title or not url:
        return None
    categories, tags = classify(f"{title} {summary}")
    record = {
        "id": f"{source['id']}:{external_id or hashlib.sha256(url.encode()).hexdigest()[:20]}",
        "source_id": source["id"],
        "external_id": str(external_id or ""),
        "record_type": record_type,
        "title": title[:500],
        "summary": summary,
        "published_at": parse_date(published_at),
        "organization": organization or source["name"],
        "category_ids": categories,
        "tags": tags,
        "url": url,
        "status": status,
        "source_state": "ok",
    }
    if extra:
        record.update(extra)
    return record


def find_xml_value(node, names: set[str]) -> str | None:
    for child in node.iter():
        if local_name(child) in names:
            value = xml_text(child)
            if value:
                return value
    return None

