from __future__ import annotations

import re
from datetime import timedelta

from lxml import html

from .common import get_url, make_record


def fetch(source: dict, state: dict, now, records: list[dict]) -> list[dict]:
    output = []
    terms = [t.casefold() for t in source.get("terms", [])]
    for offset in range(int(source.get("lookback_days", 4))):
        day = (now.date() - timedelta(days=offset)).strftime("%d-%m-%Y")
        url = source["url"]
        body, _ = get_url(url, state, f"{source['id']}:{day}", params={"date": day})
        if body is None:
            continue
        doc = html.fromstring(body)
        for anchor in doc.xpath('//a[contains(translate(@href,"PDF","pdf"),".pdf")]'):
            href = anchor.get("href", "")
            if "/publicaciones/" not in href or "/sumarios/" in href:
                continue
            try:
                row = anchor.xpath("ancestor::tr[1]")[0]
                row_text = " ".join(" ".join(row.itertext()).split())
            except IndexError:
                row_text = " ".join(" ".join(anchor.getparent().itertext()).split())
            title = re.sub(r"\s*Ver PDF\s*\(CVE[^)]*\)\s*", "", row_text, flags=re.I).strip()
            if not title:
                continue
            haystack = title.casefold()
            if not any(term in haystack for term in terms):
                continue
            cve = re.search(r"(?:CVE[- ]?)(\d{6,})", row_text, re.I)
            if not cve:
                cve = re.search(r"/(\d{6,})\.pdf", href)
            external_id = f"CVE-{cve.group(1)}" if cve else href.rsplit("/", 1)[-1]
            record = make_record(
                source=source,
                external_id=external_id,
                title=title,
                url=href,
                summary="Documento publicado en el Diario Oficial. Revisar el texto y vigencia en la fuente original.",
                published_at=day,
                organization="Diario Oficial de la República de Chile",
                record_type="norma",
                status="publicado",
                extra={"cve": external_id if external_id.startswith("CVE-") else None},
            )
            if record:
                output.append(record)
    return output

