"""Official Senate committee notices with explicit dates and subjects."""
import re
from datetime import date,timedelta
from hashlib import sha256
from urllib.parse import urljoin
from lxml import html
from .common import FetchError,get_url,make_record
from ..editorial import normalized

MONTHS={m:i+1 for i,m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}

def parse_day(value):
    m=re.search(r"\b(\d{1,2}) de ([a-z]+) de (20\d{2})\b",normalized(value))
    if not m:return None
    try:return date(int(m[3]),MONTHS[m[2]],int(m[1]))
    except (ValueError,KeyError):return None

def parse(body,source,now):
    # Senate sends UTF-8 but declares UTF-16 in its legacy meta tag.
    if isinstance(body,bytes):
        body=body.decode('utf-8-sig',errors='strict')
    doc=html.fromstring(body)
    output={}; recognized=0
    for table in doc.xpath("//table"):
        cells={}
        for row in table.xpath("./tbody/tr|./tr"):
            label=row.xpath("./th")
            content=row.xpath("./td")
            if label and content:cells[normalized(label[0].text_content())]=content[0]
        if not all(k in cells for k in ("comision","horario","materia")):continue
        headings=table.xpath("preceding::h1|preceding::h2|preceding::h3|preceding::h4")
        day=next((d for heading in reversed(headings) if (d:=parse_day(heading.text_content()))),None)
        if not day:continue
        recognized+=1
        if not now.date()<=day<=now.date()+timedelta(days=source.get("window_days",30)):continue
        name_nodes=cells["comision"].xpath("./strong")
        name=" ".join((name_nodes[0] if name_nodes else cells["comision"]).text_content().split())
        subject=" ".join(cells["materia"].text_content().split())
        timing=" ".join(cells["horario"].text_content().split())
        full=" ".join(table.text_content().split())
        if any(t in normalized(full) for t in ("sesion suspendida","sesion cancelada","se suspende la sesion")):continue
        subject_norm=normalized(subject)
        subject_norm=subject_norm.replace("ministerio de transportes y telecomunicaciones","").replace("ministro de obras publicas y de transportes y telecomunicaciones","").replace("ministro de transportes y telecomunicaciones","")
        # Subject-only scope: commission membership does not imply digital relevance.
        if not any(normalized(t) in subject_norm for t in source["terms"]):continue
        time=re.search(r"\b([01]?\d|2[0-3]):[0-5]\d\b",timing)
        if not time or not subject:continue
        bulletins=[]
        for anchor in cells["materia"].xpath(".//a[@href]"):
            m=re.search(r"boletin_ini=(\d+-\d+)",anchor.get("href",""))
            if m and m[1] not in [b["id"] for b in bulletins]:
                bulletins.append({"id":m[1],"url":urljoin(source["url"],anchor.get("href"))})
        key=sha256(f"{day}|{name}|{timing}".encode()).hexdigest()[:24]
        record=make_record(source=source,external_id=key,title="Sesión de comisión del Senado · "+name,url=source["url"],summary=subject,organization="Senado de la República",record_type="evento",status="citada; sujeta a cambios",published_at=None,extra={"event_date":day.isoformat(),"start_time":time.group(0),"commission":name,"event_type":"sesión de comisión del Senado","venue":" ".join(cells["lugar"].text_content().split()) if "lugar" in cells else None,"date_basis":"Fecha de sesión declarada en citación oficial","bulletin":bulletins[0]["id"] if bulletins else None,"related_bulletins":bulletins})
        if record:output[key]=record
    if not recognized:raise FetchError("Senado: no se reconocieron citaciones fechadas")
    return list(output.values())

def fetch(source,state,now,records):
    key=source["id"]+":citaciones-v3"
    state.setdefault("http",{}).pop(key,None)
    body,_=get_url(source["url"],state,key)
    if body is None:raise FetchError("Senado: respuesta sin snapshot completo")
    return parse(body,source,now)
