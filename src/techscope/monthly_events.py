"""Public sector events, verified against organizer announcements."""
from datetime import date
from urllib.parse import urlsplit
from .storage import DATA,SITE,read_json,atomic_json,atomic_text
def validated_events(rows):
    seen=set();out=[]
    for r in rows:
        try: date.fromisoformat(r["date"])
        except (KeyError,ValueError,TypeError):continue
        if not r.get("id") or r["id"] in seen or not r.get("title") or not r.get("organization") or not r.get("verified_on"):continue
        u=urlsplit(r.get("url") or "")
        if u.scheme!="https" or not u.hostname:continue
        seen.add(r["id"]);out.append(r)
    return sorted(out,key=lambda r:(r["date"],r.get("start_time") or "99:99",r["id"]))
def build_monthly_events():
    rows=validated_events(read_json(DATA/"curated/monthly_events.json",[]))
    atomic_json(SITE/"data/monthly-events.json",{"items":rows,"item_count":len(rows),"method":"Convocatorias verificadas con el organizador; no son plazos regulatorios."})
