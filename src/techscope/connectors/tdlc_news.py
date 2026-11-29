"""TDLC official news, only subject-matched entries with explicit dates."""
import re
from urllib.parse import urljoin, urlsplit
from lxml import html
from .common import get_url, make_record, parse_date, FetchError
from ..editorial import normalized

DATE = re.compile(r"\b(?:\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b")

def parse_listing(body, base, source):
    doc = html.fromstring(body)
    terms = tuple(normalized(t) for t in source["terms"])
    found = {}
    recognized = 0
    for a in doc.xpath("//a[@href]"):
        title = " ".join(" ".join(a.itertext()).split())
        url = urljoin(base, a.get("href"))
        host = urlsplit(url).hostname or ""
        if not (host == "tdlc.cl" or host.endswith(".tdlc.cl")) or len(title) < 25:
            continue
        if not urlsplit(url).path.strip("/") or urlsplit(url).path.strip("/") == "noticias":
            continue
        # Bound the date search to the entry's nearest small container.
        date = None
        for node in list(a.iterancestors())[:4]:
            text = " ".join(" ".join(node.itertext()).split())
            dates = set(DATE.findall(text))
            if len(text) > 1800 or len(dates) > 1:
                break
            if len(dates) == 1:
                date = next(iter(dates))
                break
        if not date or not parse_date(date):
            continue
        recognized += 1
        if not any(t in normalized(title) for t in terms):
            continue
        record = make_record(source=source, external_id=url, title=title, url=url,
            published_at=date, organization="Tribunal de Defensa de la Libre Competencia",
            record_type="noticia", summary="Actuación o noticia publicada por el TDLC. Consulte el expediente o documento original.")
        if record:
            found[url] = record
    if not recognized:
        raise FetchError("TDLC: no se reconocieron entradas fechadas en el listado; se conserva la captura anterior.")
    return list(found.values())

def fetch(source, state, now, records):
    body, response = get_url(source["url"], state, source["id"])
    return [] if body is None else parse_listing(body, response.url, source)
