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
        checked=valid_date(fields[11]) if len(fields)>11 else None
        dt=valid_date(d);category=CATEGORIES[c]
        status={"C":"Confirmado","E":"Plazo estimado","H":"Postergado","S":"Suspendida"}.get(state,"Pendiente de confirmación" if dt else "Próximo hito sin fecha confirmada")
        rows.append(dict(id="agenda-"+sha256((d+org+title).encode()).hexdigest()[:16],date=dt,end_date=valid_date(until) or dt,title=title,original_title=title,organization=org,category=category,kind=category,sector=sector,observatories=sector.split(";"),url=ALIASES.get(url,url),start_time=start or None,end_time=end or None,status=status,date_basis="calculated" if state=="E" else "explicit" if state in ("C","S") else "candidate",verified_on=(checked or "2026-11-30") if state in ("C","H") else None,evidence=note or ("Fecha contrastada con fuente enlazada." if state=="C" else "Candidato de agenda; verificar en fuente original."),event_category="sectorial" if c in "BAF" else "agenda",timezone="America/Santiago",priority="alta" if c in "LRPJQ" else "normal",region="Biobío" if "Biobío" in note else None,confidence="alta" if state=="C" else "pendiente"))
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
        # Merge only same-day individual event URLs with one confirmed counterpart.
        match=next((x for x in out if x.get("date")==r.get("date") and x.get("url")==r.get("url") and r.get("id","").startswith("discover-") and x.get("status")=="Confirmado"),None)
        if key in seen or match:continue
        seen.add(key);out.append(r)
    rows=sorted(out,key=lambda r:(r.get("date") or "9999",r.get("start_time") or "99:99",r["id"]))
    atomic_json(SITE/"data/monthly-events.json",{"generated_at":datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="minutes"),"items":rows,"item_count":len(rows),"duplicates_removed":len(previous)+len(candidates())+len(read_json(DATA/"curated/discovered_events.json",[]))-len(rows),"method":"Agenda con estados diferenciados; los candidatos no acreditan fechas confirmadas."})
    write_event_feeds(rows)


SECTOR_TOPICS={
 "ia-datos":("inteligencia artificial","proteccion de datos","govtech","ia "),
 "ciberseguridad":("ciberseguridad","seguridad digital"),
 "telecomunicaciones":("telecomunicaciones","conectividad","espectro"),
 "data-centers":("data center","infraestructura digital"),
 "economia-digital":("economia digital","fintech","libre competencia"),
 "inteligencia-empresarial":("inteligencia empresarial","inversiones","fintech","innovacion"),
}
def sector_agenda(rows,key,today,days=90):
    from datetime import timedelta
    terms=SECTOR_TOPICS.get(key,())
    end=(date.fromisoformat(today)+timedelta(days=days)).isoformat()
    return [r for r in rows if r.get("date") and today<=r["date"]<=end and r.get("status") not in {"Cancelado","Postergado","Realizado","Suspendida"} and any(term in normalized(" ".join(r.get("observatories") or [r.get("sector") or ""])) for term in terms)]

def sector_agenda_html(key):
    from html import escape
    from urllib.parse import urlencode
    rows=sector_agenda(read_json(SITE/"data/monthly-events.json",{}).get("items",[]),key,datetime.now(ZoneInfo("America/Santiago")).date().isoformat())
    rows.sort(key=lambda r:(r.get("status") not in {"Confirmado","Programado","Plazo legal"},r["date"],r.get("start_time") or "99"))
    def e(x):return escape(str(x or ""),quote=True)
    content=[]
    for r in rows[:6]:
        dt=r["date"]
        url="../calendario/?"+urlencode({"event-month":dt[:7],"reg-query":r["title"]})
        content.append(f'<article class="weekly-card"><p class="weekly-meta">{e(dt[8:10]+"/"+dt[5:7]+"/"+dt[:4])} · {e(r.get("organization"))} · {e(r.get("status"))}</p><h3><a href="{e(url)}">{e(r["title"])}</a></h3></article>')
    return '<section class="sector-latest" id="sector-agenda"><h2>Próxima agenda del observatorio</h2><p class="data-note">Actividades y plazos de los próximos 90 días. Los candidatos pendientes se distinguen de fechas confirmadas.</p><div class="weekly-list">'+("".join(content) or '<p class="empty-state">Sin actividades próximas registradas.</p>')+'</div><p><a href="../calendario/">Consultar agenda completa</a> · <a href="../agenda-rss/'+key+'.xml">RSS de eventos</a></p></section>'

def upcoming_confirmed(rows,today,days=7):
    from datetime import timedelta
    end=(date.fromisoformat(today)+timedelta(days=days)).isoformat()
    return [r for r in rows if r.get("date") and today<=r["date"]<end and r.get("status") in {"Confirmado","Programado","Plazo legal"}]

def write_event_feeds(rows):
    from xml.etree import ElementTree as ET
    from .storage import atomic_text
    from urllib.parse import urlencode
    base="https://selguetagodoy.github.io/techscope-chile/"
    today=datetime.now(ZoneInfo("America/Santiago")).date().isoformat()
    upcoming=upcoming_confirmed(rows,today,90)
    for key in ("todos",*SECTOR_TOPICS):
        selected=upcoming if key=="todos" else sector_agenda(upcoming,key,today)
        rss=ET.Element("rss",version="2.0");ch=ET.SubElement(rss,"channel")
        ET.SubElement(ch,"title").text="TechScope Chile | Agenda "+key
        ET.SubElement(ch,"link").text=base+"calendario/"
        ET.SubElement(ch,"description").text="Próximas actividades confirmadas; fechas de realización, no noticias nuevas."
        for r in selected:
            item=ET.SubElement(ch,"item")
            ET.SubElement(item,"title").text=r["date"]+" | "+r["title"]
            ET.SubElement(item,"link").text=r["url"]
            ET.SubElement(item,"guid",isPermaLink="false").text=r["id"]
            ET.SubElement(item,"description").text=" · ".join(str(x) for x in (r.get("organization"),r.get("start_time"),r.get("status"),r.get("evidence")) if x)
        atomic_text(SITE/"agenda-rss"/(key+".xml"),ET.tostring(rss,encoding="unicode",xml_declaration=True))
