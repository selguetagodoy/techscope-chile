"""Official Chamber vote results, not a determination of current legislative stage."""
from datetime import datetime
from urllib.parse import urlencode
import re
from .common import get_url, make_record, FetchError, local_name
from .camara_sessions import root, field, direct
from ..storage import DATA, read_json

def parse(body, source, bulletin, now, url):
    doc=root(body)
    project=next((x for x in doc.iter() if local_name(x)=="proyectoley"),None)
    if project is None or field(project,"numeroboletin")!=bulletin:
        raise FetchError("Proyecto no coincide con boletin solicitado")
    title=field(project,"nombre")
    votes=direct(project,"votaciones")
    if votes is None:raise FetchError("Respuesta sin coleccion de votaciones")
    rows=[]
    for v in votes:
        if local_name(v)!="votacionproyectoley":continue
        vid=field(v,"id");raw=field(v,"fecha"); result=field(v,"resultado")
        if not vid.isdigit() or not result or not title:continue
        try:dt=datetime.fromisoformat(raw)
        except ValueError:continue
        if dt.date()>now.date():continue
        totals={}
        for k in ("totalsi","totalno","totalabstencion","totaldispensado"):
            value=field(v,k)
            if not value.isdigit():break
            totals[k]=int(value)
        if len(totals)!=4:continue
        detail=source["url"].rstrip("/")+"/retornarVotacionDetalle?"+urlencode({"prmVotacionId":vid})
        kind=field(v,"tipovotacionproyectoley")
        article=field(v,"articulo")
        stage=field(v,"tramiteconstitucional")
        regulation=field(v,"tramitereglamentario")
        summary=f"{result}. {totals['totalsi']} a favor, {totals['totalno']} en contra, {totals['totalabstencion']} abstenciones, {totals['totaldispensado']} dispensados. {kind}; {stage}; {regulation}."
        if article:summary+=" Materia: "+article
        row=make_record(source=source,external_id=vid,title=f"Votaci\u00f3n {kind.lower()} ({result.lower()}): {title}",url=detail,summary=summary,published_at=dt.date().isoformat(),organization="C\u00e1mara de Diputadas y Diputados",record_type="votacion",status=result,extra={"bulletin":bulletin,"official_identifier":vid,"vote_totals":totals,"vote_type":kind,"article":article,"stage":stage,"regulatory_stage":regulation,"quorum":field(v,"quorum"),"date_basis":"Fecha de votaci\u00f3n de la C\u00e1mara","retrieved_from":url,"official_tramitacion_url":"https://www.camara.cl/legislacion/ProyectosDeLey/tramitacion.aspx?prmBOLETIN="+bulletin})
        if row:rows.append(row)
    return rows

def fetch(source,state,now,records):
    watch=set(source.get("watch_bulletins",[]))
    watch.update(x["bulletin"] for x in read_json(DATA/"curated/pipeline_normativo.json",[]) if x.get("bulletin"))
    watch.update(x["bulletin"] for x in records if x.get("record_type")=="evento" and x.get("bulletin") and str(x.get("event_date") or "")>=now.date().isoformat())
    output=[]
    for bulletin in sorted(watch)[:20]:
        if not re.fullmatch(r"\d{4,5}-\d{2}",bulletin):continue
        url=source["url"].rstrip("/")+"/retornarVotacionesXProyectoLey?"+urlencode({"prmNumeroBoletin":bulletin})
        body,_=get_url(url,state,source["id"]+":"+bulletin)
        if body is not None:output.extend(parse(body,source,bulletin,now,url))
    return output
