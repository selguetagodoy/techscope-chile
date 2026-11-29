"""Conservative deadline and legislative snapshots, with provenance."""
from .storage import DATA,SITE,read_json,atomic_json
from .editorial import normalized
from datetime import date, timedelta
import re
from .editorial import publication_time
from zoneinfo import ZoneInfo
def build_operational(records):
    curated=read_json(DATA/"curated/plazos.json",[])
    deadlines={r["id"]:r for r in curated}
    for r in records:
        if r.get("record_type")!="consulta" or not r.get("event_date"):continue
        try:day=date.fromisoformat(str(r["event_date"])[:10]).isoformat()
        except ValueError:continue
        if r.get("status") not in {"abierta","cerrada","publicada"}:continue
        deadlines[r["id"]]={"id":r["id"],"organization":r.get("organization"),"title":r.get("title"),"kind":"Consulta pública","closing_date":day,"date_basis":"extracted","url":r.get("official_index_url") or r["url"],"evidence":"Fecha de cierre extraída del aviso institucional; confirmar hora en el original."}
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
    atomic_json(SITE/"data/deadlines.json",{"items":sorted(deadlines.values(),key=lambda r:r["closing_date"])})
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
