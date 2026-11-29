from datetime import datetime
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
from lxml import html
from .common import get_url, make_record
from .subtel_consultations import spanish_date, text

def fetch(source,state,now,records):
    body,response=get_url(source["url"],state,source["id"]+":news-html")
    if body is None:return []
    root=html.fromstring(body); out=[]
    for title_node in root.xpath("//a[h2]"):
        href=urljoin(response.url,title_node.get("href",""))
        if "/noticias/" not in href:continue
        parent=title_node.getparent()
        dates=parent.xpath("./time")
        date=spanish_date(text(dates[0])) if dates else None
        if not date:continue
        summary=" ".join(text(x) for x in parent.xpath("./h3"))
        r=make_record(source=source,external_id=href,title=text(title_node),url=href,summary=summary,published_at=date,organization="Agencia Nacional de Ciberseguridad",record_type="noticia")
        if r:out.append(r)
    if not out:raise ValueError("No se identificaron noticias fechadas")
    return out
