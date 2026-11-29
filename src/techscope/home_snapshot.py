"""Build a bounded homepage projection; complete records remain in the archive."""
from collections import Counter
from datetime import datetime, timedelta
import json
from zoneinfo import ZoneInfo
from .editorial import publication_time
from .storage import read_json, atomic_text

def is_media(r):
    return str(r.get("source_id") or "").startswith(("press-","guild-","pisapapeles"))

def project(r):
    fields=("id","title","name","summary","organization","authority","source","source_id","record_type","published_at","publication_date","document_date","event_date","date","deadline","effective_date","instrument_number","instrument_type","kind","status","url","detail_url","bulletin")
    result={k:r[k] for k in fields if r.get(k) is not None}
    if "summary" in result:result["summary"]=str(result["summary"])[:420]
    return result

def build_home(site, records, now, timezone_name):
    def data(name, default=None):return read_json(site/name,default)
    local=now.astimezone(ZoneInfo(timezone_name))
    today=local.date().isoformat()
    def day(r):
        t=publication_time(r)
        return t.astimezone(local.tzinfo).date().isoformat() if t else ""
    dated=[r for r in records if not is_media(r) and day(r) and day(r)<=today]
    dated.sort(key=lambda r:str(r.get("published_at") or ""),reverse=True)
    # The first 20 are enough for the 12 displayed cards; retain separate norms.
    recent=dated[:20]
    norms=[r for r in dated if r.get("record_type")=="norma" or r.get("instrument_number")][:12]
    cgr=sorted([r for r in records if r.get("record_type")=="dictamen" and str(r.get("document_date") or day(r)) and str(r.get("document_date") or day(r))<=today],key=lambda r:str(r.get("document_date") or r.get("published_at") or ""),reverse=True)
    subset={r["id"]:project(r) for r in recent+norms+cgr[:12] if r.get("id")}
    orgs=Counter(r.get("organization") or r.get("authority") or r.get("source") or "Fuente no identificada" for r in dated)
    months=Counter(day(r)[:7] for r in dated)
    library=data("data/regulatory-library.json",{}) or {}
    library_rows=sorted([r for r in library.get("items",[]) if r.get("publication_date")],key=lambda r:r["publication_date"],reverse=True)[:12]
    calendar=data("data/regulatory-calendar.json",{}) or {}
    cal=[project(r) for r in calendar.get("items",[]) if str(r.get("date") or "")>=today]
    events=data("data/events.json",{}) or {}
    sessions=[project(r) for r in events.get("items",[]) if str(r.get("event_date") or "")>=today and ("camara" in str(r.get("source_id")) or "senado" in str(r.get("source_id")))]
    sessions.sort(key=lambda r:r["event_date"])
    pipe=data("data/pipeline_normativo.json",{}) or {}
    reports=data("reportes/index.json",[]) or []
    if isinstance(reports,dict):reports=reports.get("items",[])
    daily=next((r for r in reports if r.get("kind")=="daily"),None)
    dc=data("data/data-centers-seia.json",{}) or {}
    stats=data("data/statistics.json",{}) or {}
    indicator=next((i for i in stats.get("indicators",[]) if i.get("id")=="subtel-fixed-internet"),{})
    latest=next((r for r in reversed(indicator.get("observations",[])) if r.get("value") is not None),None)
    status=data("data/source_status.json",{}) or {}
    coverage_fields=("id","name","url","status","last_success_at")
    status={"generated_at":status.get("generated_at"),"sources":[{k:r.get(k) for k in coverage_fields} for r in status.get("sources",[])]}
    weekly=data("data/weekly.json",{}) or {}
    weekly={**{k:weekly.get(k) for k in ("coverage","generated_at","item_count")},"items":[project(r) for r in weekly.get("items",[])]}
    doc={"schema":1,"day":today,"record_count":len(records),"cgr_count":len(cgr),"orgs":orgs.most_common(8),"months":sorted(months.items())[-8:],
         "records":list(subset.values()),"weekly":weekly,"library":{"items":[project(r) for r in library_rows]},
         "calendar":{"items":cal},"events":{"items":sessions[:12]},"pipeline":{"items":[project(r) for r in pipe.get("items",[])[:2]]},
         "reports":[daily] if daily else [],"dc":{k:dc.get(k) for k in ("item_count","states","captured_at")},
         "stats":{"indicators":[{"id":"subtel-fixed-internet","observations":[latest] if latest else []}]},"status":status}
    atomic_text(site/"data/home.json",json.dumps(doc,ensure_ascii=False,separators=(",",":")))
    return doc
