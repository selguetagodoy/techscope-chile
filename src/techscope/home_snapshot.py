"""Keep the homepage payload compact and aligned with its static editorial rendering."""
from zoneinfo import ZoneInfo
import json
from .storage import read_json, atomic_text

def build_home(site, records, now, timezone_name):
    path=site/"data/home.json"
    home=read_json(path,{}) or {}
    if not isinstance(home,dict) or not isinstance(home.get("keys"),list):
        home={"schema":1,"generated_at":now.isoformat(),"headline":"La agenda digital de Chile, explicada con evidencia","dek":"Qué cambió, qué se discute y cuáles son los próximos hitos regulatorios.","editorial_headline":"","keys":[],"deadlines":[]}
    status=read_json(site/"data/source_status.json",{}) or {}
    rows=status.get("sources",[])
    available=sum(1 for row in rows if row.get("status")=="ok")
    home={
        "schema":1,
        "generated_at":status.get("generated_at") or home.get("generated_at") or now.astimezone(ZoneInfo(timezone_name)).isoformat(),
        "headline":home.get("headline","La agenda digital de Chile, explicada con evidencia"),
        "dek":home.get("dek","Qué cambió, qué se discute y cuáles son los próximos hitos regulatorios."),
        "editorial_headline":home.get("editorial_headline",""),
        "keys":home.get("keys",[])[:3],
        "deadlines":home.get("deadlines",[])[:4],
        "source_health":{"state":"ok" if rows and available==len(rows) else "partial","available":available,"total":len(rows),"generated_at":status.get("generated_at")},
    }
    from .editorial_home import update_home, media_rows
    local=now.astimezone(ZoneInfo(timezone_name))
    events=read_json(site/"data/events.json",{}) or {}
    calendar=read_json(site/"data/regulatory-calendar.json",{}) or {}
    weekly=read_json(site/"data/weekly.json",{}) or {}
    home["media"]=[{k:r.get(k) for k in ("id","title","organization","published_at","url","editorial_status","capture_method")} for r in media_rows(records,local)]
    if (site/"index.html").exists():
        update_home(site,records,weekly.get("items",[]),events.get("items",[]),calendar.get("items",[]),local)
    atomic_text(path,json.dumps(home,ensure_ascii=False,separators=(",",":")))
    return home
