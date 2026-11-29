"""Official commission session XML. This does not recover the meeting agenda."""
from datetime import datetime,timedelta,date
from urllib.parse import urlencode,urljoin
from xml.sax.saxutils import escape
import re
from requests import RequestException
from lxml import etree,html as lxml_html
from .common import SESSION,get_url,FetchError,local_name,make_record
from ..editorial import normalized

def direct(node,key):
    return next((c for c in node if local_name(c)==key),None)
def field(node,key):
    if node is None:return ""
    child=direct(node,key)
    return " ".join(" ".join(child.itertext()).split()) if child is not None else ""

def root(body):
    try:return etree.fromstring(body,parser=etree.XMLParser(resolve_entities=False,no_network=True))
    except etree.XMLSyntaxError as exc:raise FetchError("Cámara: XML inválido") from exc

def commissions(body,terms):
    doc=root(body)
    all_rows=[n for n in doc.iter() if local_name(n)=="comision" and field(n,"id").isdigit()]
    if not all_rows:raise FetchError("Cámara: sin comisiones reconocibles")
    out={}
    for node in all_rows:
        name=field(node,"nombreweb") or field(node,"nombre")
        if name and any(normalized(t) in normalized(name) for t in terms):out[field(node,"id")]=name
    if not out:raise FetchError("Cámara: no se reconocieron comisiones del ámbito digital")
    return out

def sessions(body,source,commission,name,now,url):
    doc=root(body)
    container=next((n for n in doc.iter() if local_name(n)=="comision" and field(n,"id")==commission),None)
    if container is None:raise FetchError("Cámara: respuesta sin comisión solicitada")
    collection=direct(container,"sesiones")
    if collection is None:raise FetchError("Cámara: respuesta sin colección de sesiones")
    out=[]
    for node in collection:
        if local_name(node)!="sesioncomision":continue
        sid=field(node,"id")
        raw=field(node,"fechainicio")
        status_node=direct(node,"estado")
        status=field(status_node,"nombre") or field(status_node,"descripcion") or ((" ".join(" ".join(status_node.itertext()).split())) if status_node is not None else "")
        if not sid.isdigit() or not raw:continue
        try:dt=datetime.fromisoformat(raw.replace("Z","+00:00"))
        except ValueError:continue
        if dt.tzinfo is not None:dt=dt.astimezone(now.tzinfo)
        day=dt.date()
        if not now.date()<=day<=now.date()+timedelta(days=source.get("window_days",30)):continue
        # Publish only dates explicitly returned by the official service; cancellation must not appear as upcoming.
        if any(x in normalized(status) for x in ("suspend","cancel","anulad")):continue
        title="Sesión de comisión · "+name
        record=make_record(source=source,external_id=commission+":"+sid,title=title,url=url,organization="Cámara de Diputadas y Diputados",record_type="evento",status=status or "Fecha registrada; confirmar citación",summary="Sesión registrada en OpenData. La tabla de materias y la citación deben contrastarse con la Cámara.",extra={"event_date":day.isoformat(),"start_time":dt.strftime("%H:%M") if "T" in raw and dt.strftime("%H:%M")!="00:00" else None,"commission":name,"event_type":"sesión de comisión","commission_id":commission,"session_id":sid})
        if record:out.append(record)
    return out

def soap_call(endpoint,method,params=None):
    values="".join(f"<v1:{key}>{escape(str(value))}</v1:{key}>" for key,value in (params or {}).items())
    envelope=("<?xml version=\"1.0\" encoding=\"utf-8\"?>"
              "<soap:Envelope xmlns:soap=\"http://schemas.xmlsoap.org/soap/envelope/\" "
              "xmlns:v1=\"http://opendata.camara.cl/camaradiputados/v1\">"
              f"<soap:Body><v1:{method}>{values}</v1:{method}></soap:Body></soap:Envelope>")
    headers={"Content-Type":"text/xml; charset=utf-8",
             "SOAPAction":f"\"http://opendata.camara.cl/camaradiputados/v1/{method}\""}
    try:
        response=SESSION.post(endpoint,data=envelope.encode("utf-8"),headers=headers,timeout=(8,25))
        response.raise_for_status()
        return response.content
    except RequestException as exc:
        status=getattr(getattr(exc,"response",None),"status_code",None)
        detail=f"HTTP {status}" if status else str(exc).splitlines()[0][:180]
        raise FetchError(f"Cámara OpenData SOAP {method}: {detail}") from exc

def http_post_call(endpoint,method,params=None):
    url=endpoint.rstrip()+"/"+method
    try:
        response=SESSION.post(url,data=params or {},headers={"Content-Type":"application/x-www-form-urlencoded"},timeout=(8,25))
        response.raise_for_status()
        return response.content
    except RequestException as exc:
        response=getattr(exc,"response",None)
        status=getattr(response,"status_code",None)
        excerpt=" ".join((getattr(response,"text","") or "").split())[:220]
        detail=f"HTTP {status}" if status else str(exc).splitlines()[0][:180]
        if excerpt:detail+=" · "+excerpt
        raise FetchError(f"Cámara OpenData POST {method}: {detail}") from exc

def get_or_soap(url,state,cache_key,endpoint,method,params=None):
    try:
        body,_=get_url(url,state,cache_key,params=params)
        return body
    except FetchError as exc:
        match=re.search(r"\b([45]\d{2})\b",str(exc))
        status=int(match.group(1)) if match else None
        if status not in {403,404,405,500,502,503,504}:
            raise
        try:
            return soap_call(endpoint,method,params)
        except FetchError as soap_error:
            try:
                return http_post_call(endpoint,method,params)
            except FetchError as post_error:
                raise FetchError(f"Cámara OpenData: GET falló ({exc}); SOAP 1.1 falló ({soap_error}); HTTP POST falló ({post_error})") from post_error

def fetch_opendata(source,state,now):
    base=source["url"].rstrip("/")
    key=source["id"]+":xml-index"
    # The official parameterless HTTP GET example ends with a query delimiter.
    body=get_or_soap(base+"/retornarComisionesVigentes?",state,key,base,"retornarComisionesVigentes")
    if body is not None:
        selected=commissions(body,source["commission_terms"])
        state.setdefault("commission_index",{})[source["id"]]=selected
    else:
        selected=state.get("commission_index",{}).get(source["id"])
        if not selected:raise FetchError("Cámara: sin índice de comisiones previo")
    output=[]
    for cid,name in list(selected.items())[:source.get("max_commissions",8)]:
        for year in sorted({now.year,(now.date()+timedelta(days=source.get("window_days",30))).year}):
            url=base+"/retornarSesionesXComisionYAnno?"+urlencode({"prmComisionId":cid,"prmAnno":year})
            params={"prmComisionId":cid,"prmAnno":year}
            body=get_or_soap(url,state,source["id"]+f":xml:{cid}:{year}",base,"retornarSesionesXComisionYAnno",params)
            if body is not None:output.extend(sessions(body,source,cid,name,now,url))
    return output

def spanish_day_before(node):
    previous=" ".join(" ".join(node.xpath("preceding::text()")).split())
    pattern=r"(?:LUNES|MARTES|MIERCOLES|MIÉRCOLES|JUEVES|VIERNES|SABADO|SÁBADO|DOMINGO)\s*,?\s*(\d{1,2})\s+DE\s+([A-ZÁÉÍÓÚ]+)\s+DE\s+(\d{4})"
    matches=list(re.finditer(pattern,previous,re.I))
    if not matches:return None
    match=matches[-1]
    months={m:i+1 for i,m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
    try:return date(int(match.group(3)),months[normalized(match.group(2))],int(match.group(1)))
    except (ValueError,KeyError):return None

def parse_citation_page(body,source,now,url,week_key):
    try:doc=lxml_html.fromstring(body)
    except (ValueError,TypeError) as exc:raise FetchError("Cámara: HTML de citaciones inválido") from exc
    terms=[normalized(t) for t in (source.get("commission_terms",[])+source.get("terms",[])) if normalized(t)]
    end=now.date()+timedelta(days=source.get("window_days",30))
    out=[]
    for row in doc.xpath("//tr[td]"):
        cells=row.xpath("./th|./td")
        values=[" ".join(" ".join(cell.itertext()).split()) for cell in cells]
        if len(values)<3:continue
        normalized_row=normalized(" ".join(values))
        if not terms or not any(term in normalized_row for term in terms):continue
        day=spanish_day_before(row)
        if day is None or not now.date()<=day<=end:continue
        if any(term in normalized(values[1]) for term in ("suspend","cancel","anulad")):continue
        commission=values[0]
        if not commission or normalized(commission) in {"comision","comisiones"}:continue
        time_match=re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b"," ".join(values[1:3]))
        start_time=f"{int(time_match.group(1)):02d}:{time_match.group(2)}" if time_match else None
        details=" · ".join(value for value in values[3:] if value)[:1800]
        if not details:details="Citación publicada en el calendario oficial de la Cámara."
        external_id=f"html:{week_key}:{day.isoformat()}:{normalized(commission)[:90]}:{start_time or 'hora-no-informada'}"
        record=make_record(source=source,external_id=external_id,title="Citación de comisión · "+commission,url=url,organization="Cámara de Diputadas y Diputados",record_type="evento",status="Citada",summary=details+" · Respaldo HTML oficial; OpenData no disponible.",extra={"event_date":day.isoformat(),"start_time":start_time,"commission":commission,"event_type":"citación de comisión","citation_source":"HTML oficial Cámara"})
        if record:out.append(record)
    return out

def fetch_official_agenda(source,state,now):
    today=now.date();end=today+timedelta(days=source.get("window_days",30))
    weeks={};errors=[]
    for index_url in source.get("official_index_urls",["https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx"]):
        index_key=source["id"]+":official-html-index:"+index_url.rsplit("/",1)[-1]
        cache=state.get("http",{}).get(index_key,{})
        cache.pop("etag",None);cache.pop("last_modified",None)
        try:
            body,_=get_url(index_url,state,index_key)
            if not body:raise FetchError("Índice vacío")
            doc=lxml_html.fromstring(body)
        except (FetchError,ValueError,TypeError) as exc:
            errors.append(str(exc));continue
        for href in doc.xpath("//a[@href]/@href"):
            match=re.search(r"citaciones_semana\.aspx\?prmSemana=(\d{4})-(\d{1,2})",href,re.I)
            if not match:continue
            year,week=int(match.group(1)),int(match.group(2))
            try:start=date.fromisocalendar(year,week,1)
            except ValueError:continue
            if start+timedelta(days=6)<today or start>end:continue
            weeks[(year,week)]=urljoin(index_url,href)
        if weeks:break
    if not weeks and errors:raise FetchError("Cámara: índices oficiales sin semanas verificables; "+" | ".join(errors))
    if not weeks:raise FetchError("Cámara: el índice no lista semanas dentro del horizonte")
    output=[]
    for year,week in sorted(weeks,key=lambda key:(key[0],key[1])):
        week_key=f"{year}-{week:02d}"
        url=weeks[(year,week)]
        cache_key=source["id"]+":official-html:"+week_key
        cache=state.get("http",{}).get(cache_key,{})
        cache.pop("etag",None);cache.pop("last_modified",None)
        page,_=get_url(url,state,cache_key)
        if page:output.extend(parse_citation_page(page,source,now,url,week_key))
    if not output:raise FetchError("Cámara: la agenda HTML no contiene citaciones digitales próximas reconocibles")
    return output

def fetch(source,state,now,records):
    try:
        return fetch_opendata(source,state,now)
    except FetchError as api_error:
        try:
            return fetch_official_agenda(source,state,now)
        except FetchError as html_error:
            raise FetchError(f"Cámara: OpenData falló ({api_error}); agenda oficial HTML falló ({html_error})") from html_error
