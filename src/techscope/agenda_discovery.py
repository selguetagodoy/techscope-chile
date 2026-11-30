"""Bounded public calendar discovery: first-party structured Event data only.
No login, scraping of private profiles or synthetic dates."""
import json,re
from datetime import datetime,timedelta,date
from hashlib import sha256
from urllib.parse import urljoin,urlsplit
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import requests
from lxml import html
from .storage import DATA,read_json,atomic_json
from .editorial import normalized
SOURCES=[
("ICARE","https://www.icare.cl/agenda"),
("AmCham","https://amchamchile.cl/calendario-actividades/"),
("FinteChile","https://www.fintechile.org/eventos"),
("Universidad de Chile","https://uchile.cl/agenda"),
("Universidad Católica","https://www.uc.cl/agenda/"),
("UAI","https://www.uai.cl/negocios/agenda-y-noticias/eventos"),
("GobLab UAI","https://www.uai.cl/goblab/agenda-y-noticias"),
("ACTI","https://acti.cl/"),
("ACERA","https://www.acera.cl/"),
("ANCI","https://anci.gob.cl/eventos/"),
("CENIA","https://cenia.cl/"),
("Laboratorio de Gobierno","https://www.lab.gob.cl/"),
("ISACA Santiago","https://engage.isaca.org/santiagochapter/events/calendar"),
("StartupJobs","https://www.startupjobs.cl/eventos"),
("Corfo","https://www.corfo.cl/"),
("InvestChile","https://www.investchile.gob.cl/"),
("Ecosistema Biobío","https://ecosistemabiobio.cl/eventos"),
("UCN","https://www.ucn.cl/eventos/"),
("SalaresLab Antofagasta","https://salareslab.cl/agenda/"),
("SET USM","https://set.usm.cl/"),
("OPIA FIA","https://opia.fia.cl/601/w3-propertyvalue-13909.html"),
("StartupJobs Concepción","https://www.startupjobs.cl/eventos/concepcion"),
("Congreso Futuro","https://congresofuturo.cl/"),
]
KEYWORDS={"Inteligencia artificial":("inteligencia artificial","artificial intelligence","robotica","machine learning"),"Protección de datos personales":("datos personales","privacidad","proteccion de datos","data privacy"),"Ciberseguridad":("ciberseguridad","cybersecurity","seguridad de la informacion"),"Telecomunicaciones":("telecomunic","5g","conectividad"),"Data centers":("data center","centro de datos","datacenter"),"Infraestructura digital":("infraestructura digital","cloud computing","nube privada"),"Economía digital":("economia digital","comercio electronico","transformacion digital","digitalizacion"),"Fintech":("fintech","finanzas abiertas","pagos digitales"),"GovTech":("govtech","innovacion publica","gobierno digital"),"Energía":("energia","transicion energetica"),"Innovación":("innovacion tecnologica","emprendimiento tecnologico"),"Libre competencia":("libre competencia","antitrust"),"Salud digital":("salud digital","healthtech")}
TZ=ZoneInfo("America/Santiago")
def objects(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():
            if isinstance(v,(dict,list)):yield from objects(v)
    elif isinstance(x,list):
        for y in x:yield from objects(y)
def event_rows(tree,base,label,today):
    out=[]
    for node in tree.xpath('//script[@type="application/ld+json"]'):
        try: payload=json.loads(node.text or "")
        except (ValueError,TypeError):continue
        for ev in objects(payload):
            typ=ev.get("@type",[]);types=[typ] if isinstance(typ,str) else typ
            if not any(str(t).endswith("Event") for t in types or []):continue
            title=str(ev.get("name") or "").strip();desc=str(ev.get("description") or "")[:800]
            subject=normalized(title+" "+desc)
            topics=[k for k,terms in KEYWORDS.items() if any(t in subject for t in terms)]
            if not title or not topics:continue
            raw=str(ev.get("startDate") or "")
            try:
                stamp=datetime.fromisoformat(raw.replace("Z","+00:00"));local=stamp.astimezone(TZ) if stamp.tzinfo else stamp
                day=local.date()
            except ValueError:continue
            if not today<=day<=today+timedelta(days=90):continue
            url=urljoin(base,str(ev.get("url") or base))
            if urlsplit(url).scheme!="https" or urlsplit(url).hostname!=urlsplit(base).hostname:continue
            key=sha256((normalized(title)+str(day)+label).encode()).hexdigest()[:16]
            status=str(ev.get("eventStatus") or "")
            state="Cancelado" if status.endswith("EventCancelled") else "Postergado" if status.endswith("EventPostponed") else "Reprogramado" if status.endswith("EventRescheduled") else "Pendiente de confirmación"
            org=ev.get("organizer");org=org.get("name") if isinstance(org,dict) else None
            out.append(dict(id="discover-"+key,date=day.isoformat(),title=title,original_title=title,organization=org or label,kind="Evento",category="Eventos empresariales y gremiales",sector=topics[0],observatories=topics,url=url,start_time=local.strftime("%H:%M") if "T" in raw and stamp.tzinfo else None,status=state,date_basis="structured",verified_on=None,discovered_on=today.isoformat(),evidence="Convocatoria detectada en datos estructurados públicos; requiere revisión editorial.",event_category="sectorial",timezone="America/Santiago",confidence="pendiente",priority="normal"))
    return out
def capture(source,today):
    label,url=source
    try:
        r=requests.get(url,timeout=12,headers={"User-Agent":"TechScope Chile public agenda index/1.0"},allow_redirects=True)
        r.raise_for_status()
        if urlsplit(r.url).hostname.removeprefix("www.")!=urlsplit(url).hostname.removeprefix("www."):return [],dict(source=label,url=url,state="redirected",count=0)
        tree=html.fromstring(r.content)
        rows=event_rows(tree,r.url,label,today)
        # Inspect bounded same-site links whose path explicitly identifies an event.
        links=[]
        for a in tree.xpath('//a[@href]'):
            dest=urljoin(r.url,a.get("href"));u=urlsplit(dest)
            if u.scheme=="https" and u.hostname==urlsplit(r.url).hostname and re.search(r"/(?:eventos?|agenda|events|actividad)/[^/?]+",u.path,re.I) and dest not in links:
                links.append(dest)
        for dest in links[:4]:
            try:
                page=requests.get(dest,timeout=8,headers={"User-Agent":"TechScope Chile public agenda index/1.0"})
                if page.ok and urlsplit(page.url).hostname==urlsplit(r.url).hostname:rows+=event_rows(html.fromstring(page.content),page.url,label,today)
            except (requests.RequestException,ValueError):pass
        return rows,dict(source=label,url=url,state="ok",count=len(rows))
    except (requests.RequestException,ValueError) as exc:
        return [],dict(source=label,url=url,state="error",reason=type(exc).__name__,count=0)
def merge_discovered(archive,rows,today):
    # Same organizer and individual URL plus exact normalized title identifies an event.
    # Do not infer cancellation from a missing page or merge recurring editions by title alone.
    for row in rows:
        old=archive.get(row["id"])
        if old is None and row.get("status") in {"Reprogramado","Cancelado","Postergado"}:
            matches=[x for x in archive.values() if x.get("url")==row.get("url") and normalized(x.get("title"))==normalized(row.get("title")) and normalized(x.get("organization"))==normalized(row.get("organization"))]
            if len(matches)==1:old=matches[0]
        if old:
            fields=("date","start_time","status")
            before={k:old.get(k) for k in fields};after={k:row.get(k) for k in fields}
            history=list(old.get("history",[]))
            if before!=after:history.append({"observed_on":today.isoformat(),"before":before,"after":after})
            row={**row,"id":old["id"],"discovered_on":old.get("discovered_on") or today.isoformat(),"history":history}
        archive[row["id"]]={**row,"last_observed_on":today.isoformat()}
    return archive

def main():
    today=datetime.now(TZ).date();p=DATA/"curated/discovered_events.json"
    archive={x["id"]:x for x in read_json(p,[]) if x.get("id")}
    with ThreadPoolExecutor(max_workers=6) as pool:
        results=list(pool.map(lambda s:capture(s,today),SOURCES))
    for rows,_ in results:
        merge_discovered(archive,rows,today)
    atomic_json(p,sorted(archive.values(),key=lambda x:(x["date"],x["id"])))
    atomic_json(DATA/"agenda_discovery_status.json",{"generated_at":datetime.now(TZ).isoformat(timespec="minutes"),"sources":[s for _,s in results],"candidates":len(archive)})
    print("Agenda discovery:",len(archive),"candidates;",sum(s["state"]=="ok" for _,s in results),"sources reached")
if __name__=="__main__":main()
