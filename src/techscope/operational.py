"""Conservative deadline and legislative snapshots, with provenance."""
from .storage import DATA,SITE,read_json,atomic_json
from .editorial import normalized
from datetime import date, timedelta
import re
from difflib import SequenceMatcher
from .editorial import publication_time
from zoneinfo import ZoneInfo
def _same_deadline(a,b):
    if str(a.get("closing_date") or "") != str(b.get("closing_date") or ""):
        return False
    def url_key(value):
        return str(value or "").split("#",1)[0].rstrip("/").lower()
    if not url_key(a.get("url")) or url_key(a.get("url")) != url_key(b.get("url")):
        return False
    org_a,org_b=normalized(a.get("organization") or ""),normalized(b.get("organization") or "")
    if org_a and org_b and org_a != org_b:
        return False
    title_a=normalized(re.sub(r"\([^)]*\)"," ",str(a.get("title") or "")))
    title_b=normalized(re.sub(r"\([^)]*\)"," ",str(b.get("title") or "")))
    return bool(title_a and title_b and (title_a==title_b or title_a in title_b or title_b in title_a or SequenceMatcher(None,title_a,title_b).ratio()>=0.82))

def build_operational(records):
    curated=read_json(DATA/"curated/plazos.json",[])
    deadlines={r["id"]:r for r in curated}
    framework=read_json(DATA/"curated/regulatory_framework.json",[])
    for item in framework:
        event=item.get("calendar_event")
        if not isinstance(event,dict) and item.get("deadline") and (item.get("deadline_basis") or item.get("deadline_note")):
            event={
                "id":"deadline-"+normalized(item.get("id","")).replace(" ","-"),
                "date":item.get("deadline"),
                "title":item.get("title"),
                "kind":"Cierre de consulta (calculado)" if item.get("deadline_basis")=="calculated" else "Plazo regulatorio",
                "date_basis":item.get("deadline_basis") or "explicit",
                "evidence":item.get("deadline_note") or item.get("summary"),
                "url":item.get("url"),
                "related_instruments":item.get("related_instruments") or [item.get("id")],
            }
        if not isinstance(event,dict) or not event.get("date"):
            continue
        try:day=date.fromisoformat(str(event["date"])[:10]).isoformat()
        except ValueError:continue
        event_id=event.get("id") or ("reg-"+normalized(item.get("id","" )).replace(" ","-"))
        deadlines[event_id]={
            "id":event_id,"organization":item.get("authority"),
            "title":event.get("title") or item.get("title"),
            "kind":event.get("kind") or item.get("kind"),
            "closing_date":day,"date_basis":event.get("date_basis","explicit"),
            "url":event.get("url") or item.get("url"),
            "evidence":event.get("evidence") or item.get("summary"),
            "sector":item.get("sector"),
            "status":event.get("status"),
            "related_instruments":event.get("related_instruments") or [item.get("id")],
        }
    for r in records:
        if r.get("record_type")!="consulta" or not r.get("event_date"):continue
        try:day=date.fromisoformat(str(r["event_date"])[:10]).isoformat()
        except ValueError:continue
        explicit_protocol = r.get("source_id") == "sec-protocol-consultations"
        if not explicit_protocol and r.get("status") not in {"abierta","cerrada","publicada"}:continue
        deadlines[r["id"]]={"id":r["id"],"organization":r.get("organization"),"title":r.get("title"),"kind":"Consulta de protocolo SEC" if explicit_protocol else "Consulta pública","closing_date":day,"date_basis":"extracted","url":r["url"] if explicit_protocol else (r.get("official_index_url") or r["url"]),"evidence":"Fecha de cierre extraída del aviso institucional; confirmar hora en el original."}
    months={m:i+1 for i,m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
    known_urls={x["url"] for x in deadlines.values()}
    for r in records:
        if r.get("source_id") not in {"anci-news","subtel-rss","fne-rss"} or r.get("url") in known_urls:continue
        if not any(k in normalized(r.get("title")) for k in ("consulta publica","consulta ciudadana","postulacion","convocatoria")):continue
        pub=publication_time(r)
        if not pub:continue
        local=pub.astimezone(ZoneInfo("America/Santiago")).date()
        summary=str(r.get("summary") or "")
        m=re.search(r"(?:hasta el|cierre (?:será|sera|el)|cierra el|vence el)\s+(\d{1,2}) de ([a-záéíóú]+)(?: de (\d{4}))?",summary,re.I)
        if not m:continue
        try:
            day=date(int(m[3]) if m[3] else local.year,months[normalized(m[2])],int(m[1]))
            if day<local and not m[3]:day=day.replace(year=day.year+1)
            if not 0<=(day-local).days<=180:continue
        except (ValueError,KeyError):continue
        deadlines[r["id"]]={"id":r["id"],"organization":r.get("organization"),"title":r.get("title"),"kind":"Consulta o convocatoria","closing_date":day.isoformat(),"date_basis":"extracted","url":r["url"],"evidence":m[0]+" · año según fecha del aviso; confirmar hora."}
    unique_deadlines=[]
    for candidate in deadlines.values():
        if any(_same_deadline(candidate,existing) for existing in unique_deadlines):
            continue
        unique_deadlines.append(candidate)
    atomic_json(SITE/"data/deadlines.json",{"items":sorted(unique_deadlines,key=lambda r:r["closing_date"])})
    candidates={r.get("bulletin"):r for r in records if r.get("record_type")=="proyecto" and r.get("bulletin")}
    rows=[]
    for item in read_json(DATA/"curated/pipeline_normativo.json",[]):
        r=candidates.get(item["bulletin"])
        if item.get("verified_stage"):
            rows.append({**item,"organization":"Congreso Nacional","date":item["verified_date"],"date_label":"Último hito verificado","stage":item["verified_stage"],"status":item["verified_status"],"url":item["verified_url"]})
            continue
        if not r:continue
        status=str(r.get("status") or "")
        # Only the ingestion of the legislative initiative is established. Do not infer an active stage.
        rows.append({**item,"organization":r.get("organization"),"date":r.get("published_at"),"date_label":"Ingreso registrado","stage":1,"status":status,"url":"https://www.camara.cl/legislacion/ProyectosDeLey/tramitacion.aspx?prmBOLETIN="+item["bulletin"],"source_url":r.get("url")})
    atomic_json(SITE/"data/pipeline_normativo.json",{"items":rows,"method":"Etapas documentadas, no estimación de avance. La fecha de ingreso no equivale a último movimiento; consultar expediente."})
