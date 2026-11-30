"""National ENE activity change: conservative extraction from public INE releases."""
import re
import unicodedata
from datetime import date
from urllib.parse import urljoin,urlsplit
from lxml import html
from .common import get_url,FetchError
from ..editorial import normalized
MONTHS={m:i+1 for i,m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
PATH=re.compile(r"/noticia/(\d{4})/(\d{2})/(\d{2})/la-tasa-de-desocupaci",re.I)
PERIOD=re.compile(r"trimestre\s+(?:movil\s+)?([a-z]+)\s*[-–—]\s*([a-z]+)\s+de\s+(20\d{2})")
VALUE=re.compile(r"informacion y comunicaciones\s*\(\s*([+\-−]?\d+(?:[,.]\d+)?)\s*%\s*\)")
def official(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.hostname in {"www.ine.gob.cl","ine.gob.cl"} and not p.username and not p.password
def article_links(body,base):
    doc=html.fromstring(body,parser=html.HTMLParser(encoding="utf-8"))
    urls=set()
    for a in doc.xpath("//a[@href]"):
        url=urljoin(base,a.get("href")).split("?")[0].split("#")[0]
        label=normalized(a.text_content())
        if official(url) and PATH.search(url) and "trimestre" in label and "desocupacion nacional" in label and not any(x in label for x in ("extranjera","regional","region")):
            urls.add(url)
    return sorted(urls,reverse=True)
def parse_article(body,url):
    if not official(url):return None
    doc=html.fromstring(body,parser=html.HTMLParser(encoding="utf-8"))
    headings=[normalized(x.text_content()) for x in doc.xpath("//h1")]
    heading=next((x for x in headings if "desocupacion nacional" in x),None)
    if not heading:return None
    match=PERIOD.search(heading); path=PATH.search(url)
    if not match or not path or match[2] not in MONTHS:return None
    try:
        day=date(*map(int,path.groups())).isoformat()
    except ValueError:return None
    # Use only the national paragraph before informal-employment and regional sections.
    for p in doc.xpath("//p"):
        text=' '.join(''.join(c for c in unicodedata.normalize('NFKD',p.text_content().casefold()) if not unicodedata.combining(c)).split())
        if "segun sector economico" not in text or "poblacion ocupada" not in text or "ocupadas informales" in text:continue
        m=VALUE.search(text)
        if m:
            val=float(m[1].replace("−","-").replace(",","."))
            if -100<=val<=100:
                return {"period":f"{int(match[3]):04d}-{MONTHS[match[2]]:02d}","value":val,"published_on":day,"source_url":url}
        # The national occupation paragraph exists but the activity may not be named.
        return None
    return None
def fetch(source,state,now,previous=None):
    body,response=get_url(source["url"],state,source["id"]+":index")
    if body is None:return None
    urls=article_links(body,response.url)
    if not urls:raise FetchError("INE: no se reconocieron comunicados ENE nacionales en el índice.")
    old={x["period"]:x for x in (previous or {}).get("observations",[]) if x.get("period")}
    checked=0
    for url in urls[:8]:
        content,_=get_url(url,state,source["id"]+":"+url)
        if content is None:continue
        checked+=1
        row=parse_article(content,url)
        if row and row["published_on"]<=now.date().isoformat():old[row["period"]]=row
    if not old:raise FetchError("INE: no hay valores sectoriales explícitos verificables.")
    return {"source_id":source["id"],"source_url":source["url"],"captured_at":now.isoformat(),"observations":[old[k] for k in sorted(old)],"note":"Variación interanual de ocupados en información y comunicaciones, nacional; último mes del trimestre móvil. Solo valores explícitos en comunicados ENE; no se imputan ausencias.","articles_checked":checked}
