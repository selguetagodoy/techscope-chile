from __future__ import annotations

from datetime import datetime
import unicodedata


def _fold(value):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', str(value or '').casefold()) if not unicodedata.combining(c)).split())

from lxml import etree

from .common import FetchError, canonical_url, clean_html, get_url, local_name, make_record, xml_text


def _value(node, keys: set[str]) -> str | None:
    for child in node.iter():
        if local_name(child) in keys:
            if local_name(child) == "link" and child.get("href"):
                return child.get("href")
            text = xml_text(child)
            if text:
                return text
    return None


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    body, response = get_url(source["url"], state, source["id"])
    diagnostics=state.setdefault("rss_diagnostics",{})
    if body is None:
        diagnostics[source["id"]]={"not_modified":True}
        return []
    try:
        # Some official feeds prepend whitespace before the XML declaration.
        # Keep strict XML parsing; normalize only leading ASCII whitespace.
        root = etree.fromstring(body.lstrip(b" \t\r\n"))
    except etree.XMLSyntaxError as exc:
        raise FetchError(f"Feed RSS/Atom inválido: {exc}") from exc
    if local_name(root) not in {"rss", "feed", "rdf"}:
        raise FetchError("La respuesta no es un documento RSS/Atom")
    channel_title = source.get("organization") or _value(root, {"title"}) or source["name"]
    entries = [n for n in root.iter() if local_name(n) in {"item", "entry"}]
    output = []
    counters={"received":len(entries),"topic_discarded":0,"country_discarded":0,"invalid":0,"accepted":0}
    for entry in entries:
        title = _value(entry, {"title"})
        alternate = next((child.get("href") for child in entry if local_name(child) == "link" and child.get("href") and child.get("rel", "alternate") == "alternate"), None)
        url = alternate or _value(entry, {"link"})
        if url and not url.startswith(("http://", "https://")):
            url = canonical_url(url, response.url)
        desc = _value(entry, {"description", "encoded", "summary", "content"}) or ""
        # Some official Django RSS feeds contain escaped, malformed CDATA delimiters.
        desc = desc.strip()
        if desc.startswith("<![CDATA["):
            desc = desc[len("<![CDATA["):].strip()
            if desc.endswith("]]>"):
                desc = desc[:-3].rstrip()
            elif desc.endswith("]>"):
                desc = desc[:-2].rstrip()
        if source["id"] == "anci-news" and url and url.startswith("http://anci.gob.cl/"):
            url = "https://" + url[len("http://"):]
        categories = " ".join(xml_text(n) for n in entry.iter() if local_name(n) == "category")
        text = _fold(f"{title or ''} {clean_html(desc)} {categories}")
        terms = source.get("terms", [])
        if terms and not any(_fold(t) in text for t in terms):
            counters["topic_discarded"]+=1
            continue
        country_terms = source.get("country_terms", [])
        if country_terms and not any(_fold(t) in text for t in country_terms):
            counters["country_discarded"]+=1
            continue
        guid = _value(entry, {"guid", "id"}) or url
        if source["id"] == "anci-news" and guid and guid.startswith("http://anci.gob.cl/"):
            guid = "https://" + guid[len("http://"):]
        published = _value(entry, {"pubdate", "published", "updated", "date"})
        record = make_record(
            source=source,
            external_id=guid or url,
            title=title,
            url=url,
            summary=clean_html(desc)[:source.get("summary_limit", 650)],
            published_at=published,
            organization=channel_title,
            record_type=source.get("record_type", "noticia"),
            extra=source.get("record_extra") if isinstance(source.get("record_extra"), dict) else None,
        )
        if record and record.get("published_at"):
            output.append(record)
        else:
            counters["invalid"]+=1
    counters["accepted"]=len(output)
    diagnostics[source["id"]]=counters
    return output

