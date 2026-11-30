from datetime import date,datetime
from urllib.parse import urlsplit
from hashlib import sha256
from zoneinfo import ZoneInfo
from .storage import DATA,SITE,read_json,atomic_json
from .editorial import normalized
CATEGORIES=dict(zip("LRPJB EAFQV".replace(" ",""),["Legislativo","Regulatorio","Político e institucional","Judicial y libre competencia","Eventos empresariales y gremiales","Inversiones y economía","Investigación y academia","Formación y capacitación","Consultas públicas","Convocatorias y licitaciones"]))
ALIASES={"TDLCENTEL":"https://www.tdlc.cl/causa-rol-nc-n-556-25-tdlc-fija-fecha-de-audiencia-publica-en-causa-caratulada-solicitud-de-empresa-nacional-de-telecomunicaciones-s-a-de-modificar-la-resolucion-n-59-2019-sobre/","BC":"https://www.bcentral.cl/contenido/-/detalle/calendario-de-politica-monetaria-2026","SEGUROS":"https://es.linkedin.com/posts/escuela-de-seguros_talleres-pr%C3%A1cticos-uso-de-ia-y-ciberseguridad-activity-7525957423883464704-EwZA"}
def valid_date(s):
    return date.fromisoformat("2026-"+s if len(s)==5 else s).isoformat() if s else None
def candidates():
    p=DATA/"curated/agenda_candidates.tsv"
    if not p.exists():return []
    rows=[]
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():continue
        fields=line.split("|");fields+=[""]*max(0,11-len(fields))
        d,c,org,title,sector,url,start,end,state,note,until=fields[:11]
        dt=valid_date(d);category=CATEGORIES[c]
        status={"C":"Confirmado","E":"Plazo estimado","H":"Postergado"}.get(state,"Pendiente de confirmación" if dt else "Próximo hito sin fecha confirmada")
        rows.append(dict(id="agenda-"+sha256((d+org+title).encode()).hexdigest()[:16],date=dt,end_date=valid_date(until) or dt,title=title,original_title=title,organization=org,category=category,kind=category,sector=sector,observatories=sector.split(";"),url=ALIASES.get(url,url),start_time=start or None,end_time=end or None,status=status,date_basis="calculated" if state=="E" else "explicit" if state=="C" else "candidate",verified_on="2026-11-30" if state in ("C","H") else None,evidence=note or ("Fecha contrastada con fuente enlazada." if state=="C" else "Candidato de agenda; verificar en fuente original."),event_category="sectorial" if c in "BAF" else "agenda",timezone="America/Santiago",priority="alta" if c in "LRPJQ" else "normal",region="Biobío" if "Biobío" in note else None,confidence="alta" if state=="C" else "pendiente"))
    return rows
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
    previous=validated_events(read_json(DATA/"curated/monthly_events.json",[]))
    for r in previous:
        r.update(category="Investigación y academia" if "Universidad" in r["organization"] or "GobLab" in r["organization"] else "Eventos empresariales y gremiales",observatories=[r["sector"]],timezone="America/Santiago",access=r.get("status"),status="Confirmado",confidence="alta",original_title=r["title"])
        if r["id"]=="goblab-ia-20261215":
            r.update(url="https://www.uai.cl/eventos/goblab/ia-responsable-por-diseno-el-punto-de-encuentro-entre-govtech-y-los-gobiernos-locales",end_time="13:00")
    rows=previous+candidates()+read_json(DATA/"curated/discovered_events.json",[])
    seen=set();out=[]
    for r in rows:
        key=(r.get("date"),normalized(r.get("organization")),normalized(r.get("title")))
        if key in seen:continue
        seen.add(key);out.append(r)
    rows=sorted(out,key=lambda r:(r.get("date") or "9999",r.get("start_time") or "99:99",r["id"]))
    atomic_json(SITE/"data/monthly-events.json",{"generated_at":datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="minutes"),"items":rows,"item_count":len(rows),"duplicates_removed":len(previous)+len(candidates())+len(read_json(DATA/"curated/discovered_events.json",[]))-len(rows),"method":"Agenda con estados diferenciados; los candidatos no acreditan fechas confirmadas."})
