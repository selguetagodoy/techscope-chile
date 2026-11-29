"""Public CMF consultation and recent normative indexes."""
from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urljoin, urlsplit

from lxml import html

from .common import FetchError, get_url, make_record
from ..editorial import normalized


DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d{2})\b")


def _text(node) -> str:
    return " ".join(" ".join(node.itertext()).split())


def _day(value: str) -> str | None:
    match = DATE_RE.search(value or "")
    if not match:
        return None
    try:
        return date(int(match.group(3)), int(match.group(2)), int(match.group(1))).isoformat()
    except ValueError:
        return None


def _matches_terms(value: str, terms: list[str]) -> bool:
    if not terms:
        return True
    haystack = normalized(value)
    return any(normalized(term) in haystack for term in terms if term)


def _official_url(value: str, base: str) -> str:
    resolved = urljoin(base, str(value or "").strip())
    parts = urlsplit(resolved)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not (host == "cmfchile.cl" or host.endswith(".cmfchile.cl")):
        return ""
    return resolved


def _document(body: bytes, response):
    encoding = None
    content_type = response.headers.get("Content-Type", "")
    declared = re.search(r"""(?i)\bcharset\s*=\s*['"]?([\w.-]+)""", content_type)
    if declared:
        encoding = declared.group(1)
    if not encoding and isinstance(body, (bytes, bytearray)):
        meta = re.search(rb"""<meta[^>]+charset\s*=\s*['"]?\s*([\w.-]+)""", body[:4096], re.I)
        if meta:
            encoding = meta.group(1).decode("ascii", errors="ignore")
        elif body.startswith((b"\xff\xfe", b"\xfe\xff")):
            encoding = "utf-16"
        else:
            encoding = "utf-8"
    parser = html.HTMLParser(encoding=encoding or "utf-8")
    return html.fromstring(body, parser=parser)


def _fetch_open_consultations(source: dict, state: dict, now: datetime) -> list[dict]:
    body, response = get_url(source["url"], state, source["id"])
    if body is None:
        return []
    doc = _document(body, response)
    records = []
    recognized = 0
    for row in doc.xpath("//table//tr[td]"):
        cells = row.xpath("./td")
        if len(cells) < 3:
            continue
        published = _day(_text(cells[0]))
        deadline = _day(_text(cells[1]))
        title = _text(cells[2])
        onclick = " ".join(row.xpath(".//a/@onclick"))
        identifier = re.search(r"modalDocumento\s*\(\s*(\d+)\s*\)", onclick)
        if not published or not deadline or not title or not identifier:
            continue
        recognized += 1
        if deadline < now.date().isoformat() or not _matches_terms(title, source.get("terms", [])):
            continue
        consultation_id = identifier.group(1)
        details_url = _official_url(
            f"normativa_tramite_documentos.php?id={consultation_id}",
            response.url,
        )
        if not details_url:
            continue
        published_display = date.fromisoformat(published).strftime("%d/%m/%Y")
        deadline_display = date.fromisoformat(deadline).strftime("%d/%m/%Y")
        summary = f"Consulta pública de la CMF publicada el {published_display}. El plazo para comentarios vence el {deadline_display}."
        record = make_record(
            source=source,
            external_id=consultation_id,
            title=title,
            url=details_url,
            summary=summary,
            published_at=published,
            organization=source.get("organization", "Comisión para el Mercado Financiero"),
            record_type=source.get("record_type", "consulta"),
            status="consulta pública abierta",
            extra={
                "consultation_id": consultation_id,
                "comments_deadline": deadline,
                "consultation_index_url": response.url,
                "date_basis": "Fecha de publicación del índice oficial de la CMF",
            },
        )
        if record:
            records.append(record)
    if not recognized:
        raise FetchError("No se reconocieron filas fechadas en Normativa en Consulta de la CMF.")
    return records


def _fetch_recent_normative(source: dict, state: dict, now: datetime) -> list[dict]:
    body, response = get_url(source["url"], state, source["id"])
    if body is None:
        return []
    doc = _document(body, response)
    records = []
    recognized = 0
    for row in doc.xpath("//table//tr[td]"):
        cells = row.xpath("./td")
        if len(cells) < 3:
            continue
        cell_texts = [_text(cell) for cell in cells]
        # CMF changes column order between indexes; identify dates and norm numbers
        # from the row content instead of assuming fixed positions.
        published = next((value for value in (_day(text) for text in cell_texts) if value), None)
        identifier_text = " ".join(DATE_RE.sub(" ", text) for text in cell_texts)
        number_match = re.search(r"\b(NCG|CIR|OFC)\s*(?:N[º°.]?\s*)?(\d{1,6})\b", identifier_text, re.I)
        links = row.xpath(".//a[@href]")
        pdf_anchor = next(
            (a for a in links if re.search(r"\.pdf(?:[?#].*)?$", a.get("href", ""), re.I)),
            None,
        )
        if not published or not number_match or pdf_anchor is None:
            continue
        document_url = _official_url(pdf_anchor.get("href"), response.url)
        if not document_url:
            continue

        norm_pattern = re.compile(r"\b(NCG|CIR|OFC)\s*(?:N[º°.]?\s*)?\d{1,6}\b", re.I)
        subject_candidates = []
        for value in cell_texts:
            candidate = DATE_RE.sub(" ", value)
            candidate = norm_pattern.sub(" ", candidate)
            candidate = re.sub(r"\b(?:pdf|ver|descargar|documento|texto)\b", " ", candidate, flags=re.I)
            candidate = " ".join(candidate.split()).strip(" -–—:;,.")
            if len(candidate) >= 8 and re.search(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{3}", candidate):
                subject_candidates.append(candidate)
        subject = max(subject_candidates, key=len, default="")
        if not subject:
            continue

        recognized += 1
        full_text = " ".join(cell_texts)
        if not _matches_terms(full_text, source.get("terms", [])):
            continue
        norm_type, norm_number = number_match.group(1).upper(), number_match.group(2)
        published_display = date.fromisoformat(published).strftime("%d/%m/%Y")
        title = f"{norm_type} N° {norm_number} — {subject}"
        summary = f"Normativa emitida por la CMF el {published_display}. El índice oficial enlaza el texto y sus antecedentes relacionados."
        related = []
        for anchor in links:
            href = _official_url(anchor.get("href", ""), response.url)
            label = _text(anchor)
            if href and href != document_url and label and len(related) < 8:
                related.append({"title": label[:180], "url": href})
        record = make_record(
            source=source,
            external_id=f"{norm_type}-{norm_number}-{published}",
            title=title,
            url=document_url,
            summary=summary,
            published_at=published,
            organization=source.get("organization", "Comisión para el Mercado Financiero"),
            record_type=source.get("record_type", "norma"),
            status="normativa emitida",
            extra={
                "norm_type": norm_type,
                "norm_number": norm_number,
                "related_documents": related,
                "date_basis": "Fecha de emisión del índice oficial de la CMF",
            },
        )
        if record:
            records.append(record)
    if not recognized:
        raise FetchError("No se reconocieron filas de normativa reciente en el índice oficial de la CMF.")
    return records


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    mode = source.get("mode")
    if mode == "consultations":
        return _fetch_open_consultations(source, state, now)
    if mode == "recent_norms":
        return _fetch_recent_normative(source, state, now)
    raise FetchError(f"Modo CMF no reconocido: {mode!r}")
