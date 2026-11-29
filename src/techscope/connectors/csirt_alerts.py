"""Public CSIRT alert metadata only, without indicators or technical payloads."""
import json
from urllib.parse import urljoin,urlsplit
from .common import get_url,make_record,parse_date,FetchError

def parse_items(payload,source):
    items=payload.get("items") if isinstance(payload,dict) else None
    if not isinstance(items,list):raise FetchError("Esquema inesperado de alertas ANCI")
    output=[]
    for item in items:
        if not isinstance(item,dict):continue
        title=item.get("title")
        day=item.get("date") or item.get("published_at") or item.get("publication_date")
        href=item.get("url") or item.get("link")
        if not isinstance(title,str) or not title.strip() or not parse_date(day):continue
        if not href:continue
        url=urljoin("https://anci.gob.cl/",str(href))
        if urlsplit(url).scheme!="https" or urlsplit(url).hostname not in {"anci.gob.cl","www.anci.gob.cl","csirt.gob.cl","www.csirt.gob.cl"}:continue
        record=make_record(source=source,external_id=str(item.get("code") or item.get("id") or url),title=title,url=url,published_at=day,organization="CSIRT Nacional / ANCI",record_type="noticia",summary="Alerta pública de ciberseguridad. Consulte la publicación oficial para conocer las medidas recomendadas.",extra={"regulatory_sector":"ciberseguridad","document_kind":"alerta técnica; no es norma"})
        if record:output.append(record)
    if items and not output:raise FetchError("Alertas sin metadatos verificables; no se generaron registros.")
    return output

def fetch(source,state,now,records):
    output=[]
    for page in range(1,int(source.get("max_pages",2))+1):
        body,_=get_url(source["url"],state,f"{source['id']}:{page}",params={"page":page,"page_size":source.get("page_size",50)})
        if body is None:break
        payload=json.loads(body)
        found=parse_items(payload,source)
        output.extend(found)
        if len(payload["items"])<source.get("page_size",50):break
    return output
