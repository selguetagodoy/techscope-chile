"""Dated legislative documents exposed by Senate's public XML service."""
from datetime import datetime
from urllib.parse import urlsplit
import hashlib
import re
from html.entities import name2codepoint
from lxml import etree
from .common import get_url,make_record,FetchError
from ..storage import DATA,read_json
from ..editorial import normalized

def parse(body,source,bulletin,now,url):
    def entity(m):
        n=m.group(1).decode("ascii")
        return m.group(0) if n in {"amp","lt","gt","quot","apos"} or n not in name2codepoint else ("&#%d;"%name2codepoint[n]).encode("ascii")
    body=re.sub(rb"&([A-Za-z][A-Za-z0-9]+);",entity,body)
    root=etree.fromstring(body,parser=etree.XMLParser(resolve_entities=False,no_network=True))
    projects=root.xpath("./proyecto[descripcion/boletin=$b]",b=bulletin)
    if len(projects)!=1:raise FetchError("Senado: boletin no coincide con expediente")
    project=projects[0]
    def value(node,path):return " ".join(str(node.findtext(path) or "").split())
    title=value(project,"descripcion/titulo")
    if not title:raise FetchError("Senado: expediente sin titulo")
    results=[]
    for section,tag,datefield,linkfield in (("indicaciones","indicacion","FECHA","LINK_INDICACION"),("oficios","oficio","FECHA","LINK_OFICIO"),("informes","informe","FECHAINFORME","LINK_INFORME")):
        for node in project.findall(section+"/"+tag):
            detail=value(node,"DESCRIPCION") or value(node,"TRAMITE")
            if section=="oficios" and "indicaci" not in normalized(detail):continue
            kind="indicacion" if section in ("indicaciones","oficios") else "informe_legislativo"
            label="Indicaciones - documento" if section=="indicaciones" else "Oficio relativo a indicaciones" if section=="oficios" else "Informe de comision"
            original=value(node,linkfield)
            parsed=urlsplit(original)
            if parsed.scheme not in ("http","https") or not (parsed.hostname=="senado.cl" or (parsed.hostname or "").endswith(".senado.cl")):continue
            link=parsed._replace(scheme="https").geturl()
            try:day=datetime.strptime(value(node,datefield),"%d/%m/%Y").date()
            except ValueError:continue
            if day>now.date():continue
            external=hashlib.sha256((bulletin+"|"+link).encode()).hexdigest()[:24]
            row=make_record(source=source,external_id=external,title=f"{label}: {title}",url=link,summary=detail,published_at=day.isoformat(),organization="Senado de Chile",record_type=kind,status="Documento registrado en expediente",extra={"bulletin":bulletin,"official_identifier":external,"stage":value(node,"ETAPA"),"document_kind":section,"document_number":value(node,"NUMERO"),"date_basis":"Fecha documental declarada en expediente del Senado","retrieved_from":url,"official_tramitacion_url":url})
            if row:results.append(row)
    return results

def fetch(source,state,now,records):
    watched=set(source.get("watch_bulletins",[]))
    watched.update(x["bulletin"] for x in read_json(DATA/"curated/pipeline_normativo.json",[]) if x.get("bulletin"))
    watched.update(x["bulletin"] for x in records if x.get("record_type")=="evento" and x.get("bulletin") and str(x.get("event_date") or "")>=now.date().isoformat())
    rows=[];failures=[]
    for b in sorted(watched)[:20]:
        if not re.fullmatch(r"[0-9]{4,5}-[0-9]{2}",b):continue
        url=source["url"].format(bulletin=b.split("-")[0])
        try:
            body,_=get_url(url,state,source["id"]+":"+b)
            if body is not None:rows.extend(parse(body,source,b,now,url))
        except Exception as exc:
            failures.append(b)
            state.get("http",{}).pop(source["id"]+":"+b,None)
    if failures:
        # Do not silently report success for partial coverage.
        raise FetchError("Senado: expedientes no verificables: "+", ".join(failures))
    return rows
