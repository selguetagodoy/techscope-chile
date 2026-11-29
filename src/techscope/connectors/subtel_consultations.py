from __future__ import annotations
import re
from datetime import datetime
from hashlib import sha256
from urllib.parse import urljoin
from lxml import html
from .common import get_url, make_record
from ..editorial import normalized

MONTHS={k:i+1 for i,k in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
def spanish_date(text):
    m=re.search(r"\b(\d{1,2}) de ([a-záéíóú]+) de? ?(\d{4})\b",text.casefold())
    if m:
        try:return datetime(int(m[3]),MONTHS[normalized(m[2])],int(m[1])).date().isoformat()
        except (ValueError,KeyError):pass
    return None
def text(n):return " ".join(n.text_content().split())
def fetch(source,state,now,records):
    body,response=get_url(source["url"],state,source["id"]+":grouped-v2")
    if body is None:return []
    doc=html.fromstring(body)
    blocks=doc.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," post ")]')
    if not blocks:raise ValueError("No se encontró el listado oficial de consultas")
    out=[]; heading=None; nodes=[]; section=""; seen=set()
    def flush():
        if not heading or not nodes:return
        links=[]; primary=None; start=None; end=None
        for n in nodes:
            t=text(n); norm=normalized(t)
            if "a contar del" in norm:
                start=spanish_date(t)
                split=re.split(r"cierre se efectuará|cierre se efectuara|hasta el",t,flags=re.I)
                if len(split)>1:end=spanish_date(split[-1])
            for a in n.xpath(".//a[@href]"):
                u=urljoin(response.url,a.get("href"));
                if not u.startswith(("https://","http://")) or u in seen:continue
                parent=a.getparent(); label=text(parent) if parent is not None else text(a)
                label=re.sub(r"\(?descargar (archivo|comentario|documento)\)?","",label,flags=re.I).strip(" ():-")
                if not label or len(label)>350:continue
                if not re.search(r"\.(pdf|docx?|xlsx?|zip)(?:$|[?#])",u,re.I):continue
                seen.add(u);links.append({"title":label,"url":u})
                if "texto completo" in normalized(label):primary=u
        if not links:return
        start=start or spanish_date(heading)
        primary=primary or links[0]["url"]
        key=sha256(normalized(heading).encode()).hexdigest()[:24]
        record=make_record(source=source,external_id="consulta-"+key,title=heading,url=primary,summary="Consulta pública de SUBTEL. "+str(len(links))+" documentos asociados en la página institucional.",published_at=None,organization="SUBTEL",record_type="consulta",status="cerrada" if section=="cerradas" else "abierta",extra={"consultation_start":start,"event_date":end,"event_type":"consulta pública","attachments":links,"official_index_url":response.url})
        if record:out.append(record)
    for n in max(blocks,key=lambda b:sum(n.tag==chr(104)+chr(51) for n in b)):
        if n.tag=="h3":
            t=text(n)
            if "consultas ciudadanas abiertas" in normalized(t) or "consultas ciudadanas cerradas" in normalized(t):
                flush();heading=None;nodes=[];section="cerradas" if "cerradas" in normalized(t) else "abiertas"
            elif section:
                flush();heading=t;nodes=[]
        elif heading:nodes.append(n)
    flush()
    if not out:raise ValueError("No se identificaron consultas con documentos asociados")
    return out
