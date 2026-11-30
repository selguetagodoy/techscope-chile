"""Official gazette: general and individual acts, with edition and issuer provenance."""
from __future__ import annotations

import re
from datetime import timedelta
from urllib.parse import urljoin, urlsplit, parse_qs
from lxml import html
from .common import FetchError, get_url, make_record
from ..editorial import normalized


def parse_edition(body, source, day, page_url, section):
    doc = html.fromstring(body.decode('utf-8-sig',errors='replace') if isinstance(body,bytes) else body)
    output = []
    terms = [normalized(t) for t in source.get("terms", [])]
    edition = (parse_qs(urlsplit(page_url).query).get("edition") or [None])[0]
    expected_date = day.strftime("%Y/%m/%d")
    recognized = bool(doc.xpath('//p[contains(@class,"nofound")] | //td[contains(@class,"title2")]'))
    if not recognized:
        raise FetchError("Diario Oficial: formato de edición no reconocido")
    issuer = None
    power = None
    for row in doc.xpath("//tr"):
        headings = row.xpath('./td[contains(@class,"title3") or contains(@class,"title4")]')
        if headings:
            cell = headings[0]
            value = " ".join(cell.text_content().split())
            if "title3" in cell.get("class",""):
                power = value
                issuer = None
            else:
                issuer = value
            continue
        for anchor in row.xpath('./td/a[contains(translate(@href,"PDF","pdf"),".pdf")]'):
            href = urljoin(page_url, anchor.get("href", ""))
            path = urlsplit(href).path
            if "/publicaciones/" not in path or "/sumarios/" in path:
                continue
            # Prevent redirects to another date from silently misdating the act.
            if f"/publicaciones/{expected_date}/" not in path:
                continue
            if (urlsplit(href).hostname or "").lower() not in {"www.diariooficial.interior.gob.cl","diariooficial.interior.gob.cl"}:
                continue
            # The official index also emits HTTP PDF links; HTTPS serves the same path.
            if href.startswith("http://"):
                href = "https://" + href[len("http://"):]
            cells = row.xpath("./td")
            if not cells:
                continue
            title = " ".join(cells[0].text_content().split())
            if not title or not any(t in normalized(title) for t in terms):
                continue
            cve = re.search(r"CVE[- ]?(\d{6,})", anchor.text_content(), re.I) or re.search(r"/(\d{6,})\.pdf$",path,re.I)
            if not cve:
                continue
            external_id = f"CVE-{cve.group(1)}"
            # Section and document identifiers are metadata, not inferred legal validity.
            number = re.match(r"(Ley|Decreto(?: supremo| exento)?|Resolución(?: exenta)?|Extracto)\s*(?:número|N[°º.]|Nro\.)?\s*([\d.]+)",title,re.I)
            record = make_record(source=source, external_id=external_id, title=title, url=href,
                summary="Acto publicado en el Diario Oficial. Consultar texto y vigencia en el PDF oficial.",
                published_at=day.isoformat(), organization=issuer or "Diario Oficial de la República de Chile",
                record_type="norma", status="publicado",
                extra={"cve":external_id,"gazette_section":section,"edition":edition,
                       "issuing_power":power,"instrument_type":number.group(1) if number else None,
                       "instrument_number":number.group(2).rstrip(".") if number else None,
                       "edition_url":page_url})
            if record:
                output.append(record)
    return output


def edition_options(body, page_url, day):
    doc = html.fromstring(body.decode("utf-8-sig",errors="replace") if isinstance(body,bytes) else body)
    options = {}
    for href in doc.xpath('//a[contains(@href,"edition=")]/@href'):
        parsed = parse_qs(urlsplit(urljoin(page_url,href)).query)
        edition = (parsed.get("edition") or [""])[0]
        display = (parsed.get("date") or [""])[0]
        if display == day.strftime("%d-%m-%Y") and re.fullmatch(r"\d+(?:-[A-Z]+)?",edition):
            params = {"date":display,"edition":edition}
            if parsed.get("v"):params["v"]=parsed["v"][0]
            options[edition]=params
    return list(options.values())


def fetch(source, state, now, records):
    output = {}
    for offset in range(int(source.get("lookback_days", 7))):
        day = now.date() - timedelta(days=offset)
        display = day.strftime("%d-%m-%Y")
        # Always inspect the selector for recent dates; additional editions can appear later.
        index_url = urljoin(source["url"],"index.php")
        index_key=f"{source['id']}:v3:index:{display}"
        state.setdefault("http",{}).pop(index_key,None)
        body, response = get_url(index_url,state,index_key,params={"date":display})
        if body is None:
            continue
        if "select_edition.php" in urlsplit(response.url).path:
            editions = edition_options(body,response.url,day)
            if not editions:raise FetchError("Diario Oficial: selector sin ediciones reconocibles")
        else:
            editions = [{"date":display}]
            for record in parse_edition(body,source,day,response.url,"Normas generales"):
                output[record["id"]]=record
        for params in editions:
            for section, route in (("Normas generales","index.php"),("Normas particulares","normas_particulares.php")):
                if route=="index.php" and "edition" not in params:continue
                url=urljoin(source["url"],route)
                page,r=get_url(url,state,f"{source['id']}:v3:{route}:{display}:{params.get('edition','default')}",params=params)
                if page is None:continue
                for record in parse_edition(page,source,day,r.url,section):
                    output[record["id"]]=record
    return list(output.values())
