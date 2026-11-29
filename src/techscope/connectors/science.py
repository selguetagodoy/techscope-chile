from lxml import html
from urllib.parse import urljoin,urlsplit
import re
from .common import get_url, make_record
from .subtel_consultations import spanish_date
from ..editorial import normalized
def fetch(source,state,now,records):
    body,res=get_url(source["url"],state,source["id"])
    if body is None:return []
    doc=html.fromstring(body);found={}
    for a in doc.xpath('//a[contains(@href,"/noticias/")]'):
        u=urljoin(res.url,a.get("href",""))
        if not urlsplit(u).path.strip("/").startswith("noticias/") or "?" in u:continue
        if not any(t in normalized(u) for t in ("inteligencia-artificial","datos-personales","ciberseguridad","digital","data-center","elevenlabs","openai","tecnologias-emergentes")):continue
        found[u]=1
    out=[]
    for url in list(found)[:12]:
        b,_=get_url(url,state,source["id"]+":"+url)
        if b is None:continue
        d=html.fromstring(b)
        title=" ".join(d.xpath("//h1//text()")).strip()
        dates=d.xpath('//meta[@property="article:published_time"]/@content|//time/@datetime')
        if not dates:continue
        summary=" ".join(d.xpath('//meta[@name="description"]/@content|//meta[@property="og:description"]/@content'))
        r=make_record(source=source,external_id=url,title=title,url=url,summary=summary,published_at=dates[0],organization="Ministerio de Ciencia, Tecnología, Conocimiento e Innovación",record_type="noticia")
        if r:out.append(r)
    if found and not out and not any(r.get("source_id")==source["id"] for r in records):raise ValueError("No se identificaron fechas de publicación verificables.")
    return out
