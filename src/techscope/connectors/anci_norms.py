"""Index official ANCI instruments; publication date only from explicit Diario Oficial URL."""
from lxml import html
from urllib.parse import urljoin,urlsplit
import re
from .common import get_url,make_record,FetchError
from ..editorial import normalized
def fetch(source,state,now,records):
    out=[]
    for page in ("decretos","resoluciones","instrucciones"):
        url=urljoin(source["url"],page+"/")
        body,res=get_url(url,state,source["id"]+":"+page)
        if body is None:continue
        count=0
        for a in html.fromstring(body).xpath("//li/a[@href]"):
            name=" ".join(a.text_content().split())
            if not re.match(r"^(instruccion general|resolucion|decreto|dfl)\b",normalized(name)):continue
            title=" ".join(a.getparent().text_content().split())
            href=urljoin(res.url,a.get("href"))
            if urlsplit(href).scheme!="https":continue
            m=re.search(r"/publicaciones/(\d{4})/(\d{2})/(\d{2})/",href)
            date="-".join(m.groups()) if m else None
            status="Derogado según catálogo ANCI" if normalized(title).startswith("derogado") else "Incluido en catálogo oficial"
            r=make_record(source=source,external_id=href,title=title,url=href,published_at=date,organization="Agencia Nacional de Ciberseguridad",record_type="norma",status=status,extra={"instrument":name,"official_index_url":url,"regulatory_sector":"ciberseguridad"})
            if r:out.append(r);count+=1
        if not count:raise FetchError("No se identificaron actos en "+page)
    return out
