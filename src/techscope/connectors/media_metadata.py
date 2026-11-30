"""Discover public editorial links and validate publication dates from public metadata only."""
from datetime import timedelta
from urllib.parse import urljoin,urlsplit
import re,json
from lxml import html
from .common import get_url,make_record,FetchError,parse_date
from ..editorial import normalized,publication_time

def doc(body):
    return html.fromstring(body,parser=html.HTMLParser(encoding="utf-8"))

def same_host(url,host):
    h=urlsplit(url).hostname or ""
    return h==host or h.endswith("."+host)

def metadata(body,source,url,now):
    d=doc(body)
    meta={str(x.get("property") or x.get("name") or "").lower():x.get("content") for x in d.xpath("//meta[@content]")}
    date=next((meta.get(k.lower()) for k in source["publication_fields"] if meta.get(k.lower())),None)
    title=(meta.get("og:title") or "").strip()
    if source.get("official_heading"):
        heads=d.xpath("//h1")
        title=" ".join(heads[0].text_content().split()) if len(heads)==1 else ""
        from .official_dated import MONTHS
        nodes=d.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' date ')]")
        if len(nodes)==1:
            m=re.match(r"([a-z]+) ([0-9]{1,2}), (20[0-9]{2})",normalized(nodes[0].text_content()))
            if m and m[1] in MONTHS:date=f"{m[3]}-{MONTHS[m[1]]:02d}-{int(m[2]):02d}"
    if not date and source.get("jsonld_date"):
        for script in d.xpath("//script[@type='application/ld+json']"):
            try:payload=json.loads(script.text or "")
            except (ValueError,TypeError):continue
            for item in payload.get("@graph",[payload]) if isinstance(payload,dict) else []:
                if isinstance(item,dict) and item.get("@type") in ("NewsArticle","Article") and item.get("datePublished"):
                    date=item["datePublished"];break
            if date:break
    for suffix in source.get("title_suffixes",[]):
        if title.endswith(suffix):title=title[:-len(suffix)].strip()
    published=parse_date(date)
    stamp=publication_time({"published_at":published})
    if not stamp or not title or len(title)<20 or stamp>now+timedelta(minutes=10) or stamp<now-timedelta(days=30):return None
    canonical=d.xpath("//link[@rel='canonical']/@href")
    if canonical:
        candidate=urljoin(url,canonical[0])
        if not same_host(candidate,source["host"]) or not re.search(source["link_pattern"],urlsplit(candidate).path):return None
        url=candidate
    summary="" if source.get("official_heading") else (meta.get("og:description") or meta.get("description") or "").strip()[:180]
    if not any(normalized(t) in normalized(title+" "+summary) for t in source["terms"]):return None
    return make_record(source=source,external_id=url,title=title,url=url,published_at=published,summary=summary,organization=source["organization"],record_type="noticia",extra={"date_basis":"Metadato de publicacion declarado por el medio","retrieved_from":source["url"]})

def fetch(source,state,now,records):
    body,res=get_url(source["url"],state,source["id"]+":index",accept="text/html,application/xhtml+xml")
    if body is None:return []
    d=doc(body)
    links={}
    for a in d.xpath("//a[@href]"):
        url=urljoin(res.url,a.get("href"))
        if not same_host(url,source["host"]) or not re.search(source["link_pattern"],urlsplit(url).path):continue
        if not any(source["headline_class"] in (p.get("class") or "").split() for p in [a,*a.iterancestors()]):continue
        title=" ".join(a.text_content().split())
        if len(title)<25:continue
        links[url.split("#")[0].split("?")[0]]=title
    if not links:raise FetchError("No se reconocieron titulares del indice publico")
    candidates=[(u,t) for u,t in links.items() if any(normalized(k) in normalized(t) for k in source["terms"])]
    output=[];errors=0
    for url,title in candidates[:source.get("max_articles",8)]:
        try:
            raw,r=get_url(url,state,source["id"]+":"+url,accept="text/html,application/xhtml+xml")
            if raw is None:continue
            if not same_host(r.url,source["host"]):continue
            item=metadata(raw,source,r.url,now)
            if item:output.append(item)
        except FetchError:errors+=1
    if candidates and errors==min(len(candidates),source.get("max_articles",8)):raise FetchError("No fue posible verificar metadatos publicos de los candidatos")
    return output
