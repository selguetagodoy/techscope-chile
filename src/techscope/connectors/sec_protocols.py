"""SEC public consultation protocols: only explicit table fields, no inferred dates."""
import re
from urllib.parse import urljoin, urlsplit
from lxml import html
from .common import get_url, make_record, FetchError
from .official_dated import dates_in
from ..editorial import normalized

def txt(node):
    return " ".join(node.text_content().split())

def parse(body, base, source):
    doc=html.fromstring(body, parser=html.HTMLParser(encoding="utf-8"))
    results={}
    recognized=0
    for table in doc.xpath("//table"):
        rows=table.xpath(".//tr")
        if not rows: continue
        headers=[normalized(txt(c)) for c in rows[0].xpath("./th|./td")]
        closing=next((i for i,h in enumerate(headers) if any(t in h for t in ("cierre","termino","vencimiento","fecha final","fecha limite"))),None)
        opening=next((i for i,h in enumerate(headers) if any(t in h for t in ("inicio","apertura","publicacion"))),None)
        protocol=next((i for i,h in enumerate(headers) if "protocolo" in h),None)
        product=next((i for i,h in enumerate(headers) if "producto" in h),None)
        if protocol is None and product is None: continue
        standard=next((i for i,h in enumerate(headers) if h=="norma"),None)
        category=next((i for i,h in enumerate(headers) if "categoria" in h),None)
        for row in rows[1:]:
            cells=row.xpath("./td|./th")
            if not cells: continue
            # Restrict matching and summaries to product, protocol and standard; exclude contact details.
            text=" · ".join(txt(cells[i]) for i in (protocol,product,category,standard) if i is not None and i<len(cells))
            links=[]
            for a in row.xpath(".//a[@href]"):
                u=urljoin(base,a.get("href"))
                host=urlsplit(u).hostname or ""
                if (host=="sec.cl" or host.endswith(".sec.cl")) and re.search(r"\.pdf(?:$|[?#])",u,re.I):
                    links.append((u,txt(a)))
            if not links or not text:continue
            recognized+=1
            if not any(normalized(t) in normalized(text) for t in source["terms"]):continue
            def cell_date(index):
                ds=dates_in(txt(cells[index])) if index is not None and index<len(cells) else set()
                return next(iter(ds)) if len(ds)==1 else None
            label=" · ".join(dict.fromkeys(txt(cells[i]) for i in (protocol,product) if i is not None and i<len(cells) and txt(cells[i])))
            if not label:continue
            # Opening and closing dates are consultation dates, not publication dates.
            start,end=cell_date(opening),cell_date(closing)
            url=links[0][0]
            r=make_record(source=source,external_id=url,title="Consulta pública de protocolo de certificación SEC: "+label,url=url,summary=text[:350],published_at=None,organization="SEC",record_type="consulta",extra={"consultation_start":start,"event_date":end,"event_type":"consulta pública SEC","official_index_url":base,"attachments":[{"url":u,"title":name or "Documento asociado"} for u,name in links],"date_basis":"Fechas explícitas de la tabla oficial; sin inferir publicación"})
            if r:results[url]=r
    if not recognized:raise FetchError("No se reconoció una tabla de protocolos SEC; se conserva el último snapshot.")
    return list(results.values())

def fetch(source,state,now,records):
    body,response=get_url(source["url"],state,source["id"]+":table-v1")
    if body is None:return []
    return parse(body,response.url,source)
