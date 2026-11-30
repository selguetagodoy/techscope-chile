"""Server-rendered editorial home: same records, no additional fetch or manual dependency."""
from datetime import timedelta, date
from html import escape
from pathlib import Path
import re
from .editorial import editorial_eligible, ranked_editorial, publication_time
from .storage import atomic_text

def e(v):
    return escape(str(v or ""),quote=True)

def href(v):
    return e(v) if str(v or "").startswith(("https://","http://")) else ""

def display_title(value):
    """Remove duplicated lead-in dates and appended article text, preserving the source record."""
    title = str(value or "").strip()
    title = re.sub(r"^\d{2}/\d{2}/\d{4}\s+", "", title)
    match = re.search(r"\s+El \d{1,2} de [a-z]+ de \d{4},", title, flags=re.I)
    if match and match.start() > 35:
        title = title[:match.start()].strip()
    return title or str(value or "")

def card(r):
    link=href(r.get("url"))
    if not link:return ""
    from .editorial import publication_time
    from zoneinfo import ZoneInfo
    source=r.get("organization") or r.get("authority") or "Organismo no identificado"
    media=str(r.get("source_id") or "").startswith(("press-","guild-","pisapapeles")) or r.get("editorial_status")=="attributed_media"
    labels={"norma":"Norma","dictamen":"Dictamen","proyecto":"Proyecto","consulta":"Consulta","noticia":"Prensa","alerta":"Alerta técnica","licitacion":"Compra pública","evento":"Hito"}
    kind="Prensa" if media else labels.get(str(r.get("record_type") or "").casefold(),"Documento")
    stamp=publication_time(r)
    if stamp:
        local=stamp.astimezone(ZoneInfo("America/Santiago"))
        months=("ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic")
        date_label=f"{local.day} {months[local.month-1]} {local.year}"
        if re.search(r"[T ]\d{2}:\d{2}",str(r.get("published_at") or "")):
            date_label+=f", {local:%H:%M} h de Chile"
    else:
        date_label="Fecha no confirmada"
    from .static_pages import editorial_title
    title=display_title(editorial_title(r))
    summary=str(r.get("summary") or "").strip()
    excerpt=summary[:360]
    truncated=len(summary)>360 or summary.endswith(("…","...","[…]","[...]"))
    follow_label="Seguir en la fuente original" if truncated or not summary else "Fuente original"
    detail=(f'<p class="footnote">Extracto parcial.</p>' if truncated else "") if summary else '<p>Extracto no disponible.</p>'
    return f'<article class="ts-editorial-item"><p class="ts-meta">{e(kind)} · {e(date_label)} · {e(source)}</p><h3><a href="{link}" target="_blank" rel="noopener noreferrer">{e(title)}</a></h3>{("<p>"+e(excerpt)+"</p>") if summary else ""}{detail}<p class="ts-follow-source"><a href="{link}" target="_blank" rel="noopener noreferrer">{follow_label} ↗</a></p></article>'

def agenda_rows(events,calendar,start,end,today):
    selected={}
    for r in list(events)+list(calendar):
        day=str(r.get("event_date") or r.get("date") or "")[:10]
        if not (max(start,today).isoformat()<=day<=end.isoformat()) or r.get("agenda_active") is False or not href(r.get("url")):continue
        status=str(r.get("status") or "").casefold()
        if "vencida" in status or "cancelada" in status or "suspendida" in status:continue
        key=(day,str(r.get("bulletin") or r.get("title")),str(r.get("start_time") or ""),str(r.get("commission") or r.get("organization") or ""))
        selected.setdefault(key,{**r,"_day":day})
    return sorted(selected.values(),key=lambda r:(r["_day"],r.get("start_time") or "99:99",r.get("title") or ""))

def agenda_html(events,calendar,start,today):
    end=start+timedelta(days=6)
    rows=agenda_rows(events,calendar,start,end,today)
    result=[]
    previous=None
    weekdays=("Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo")
    for r in rows:
        day=date.fromisoformat(r["_day"])
        if day!=previous:
            count=sum(x["_day"]==r["_day"] for x in rows)
            result.append(f'<h3 class="agenda-day">{weekdays[day.weekday()]} {day:%d/%m} <span>· {count} actividad{"es" if count!=1 else ""}</span></h3>')
            previous=day
        meta=" · ".join(str(x) for x in (r.get("start_time"),r.get("commission") or r.get("organization")) if x)
        matter=r.get("citation") or r.get("summary") or r.get("evidence")
        details=[("Boletín",r.get("bulletin")),("Invitados",r.get("invited")),("Estado",r.get("status")),("Materia",matter)]
        detail="".join(f'<p><strong>{e(label)}:</strong> {e(value)}</p>' for label,value in details if value)
        project=""
        bulletin=str(r.get("bulletin") or "")
        if re.fullmatch(r"\d{4,5}-\d{2}",bulletin):
            project=f' · <a href="https://www.camara.cl/legislacion/ProyectosDeLey/tramitacion.aspx?prmBOLETIN={e(bulletin)}" target="_blank" rel="noopener noreferrer">Ver proyecto</a>'
        result.append(f'<details class="weekly-card"><summary><span class="weekly-meta">{e(meta)}</span><br><strong>{e(r.get("title"))}</strong></summary>{detail}<p><a href="{href(r.get("url"))}" target="_blank" rel="noopener noreferrer">Consultar fuente oficial</a>{project}</p></details>')
    return f'<p class="weekly-meta agenda-day">{start:%d/%m}-{end:%d/%m} · {len(rows)} actividades registradas · sujetas a cambios</p>'+("".join(result) or '<p class="empty-state">No hay actividades futuras registradas para este período. Consulta las agendas oficiales.</p>')

def media_rows(records,local,exclude=()):
    from .editorial import MEDIA_DOMAINS, chile_context
    start=local-timedelta(days=7)
    rows=[r for r in records if r.get("id") not in exclude and (r.get("source_id") in MEDIA_DOMAINS or str(r.get("source_id") or "").startswith(("press-","guild-"))) and (p:=publication_time(r)) and start<=p<=local and (r.get("editorial_status") in {"attributed_media","reviewed"} or r.get("capture_method")=="manual_source_index") and href(r.get("url")) and (chile_context(r) or r.get("capture_method")=="manual_source_index")]
    return ranked_editorial(rows,local)[:4]

def update_home(site,records,weekly,events,calendar,local):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    start=local-timedelta(hours=24)
    selected=[r for r in records if editorial_eligible(r) and (stamp:=publication_time(r)) and start<=stamp.astimezone(local.tzinfo)<=local and href(r.get("url"))]
    ranked=ranked_editorial(selected,local)
    daily="".join(card(r) for r in ranked[:5]) or '<p class="empty-state">No hay novedades confirmadas en las últimas 24 horas. Consulta el radar documental y las fuentes originales.</p>'
    bulletin={}
    for r in records:
        if r.get("source_id")=="diario-oficial" or "diariooficial.interior.gob.cl" in str(r.get("url") or "").casefold():
            stamp=publication_time(r)
            if stamp and local-timedelta(days=7)<=stamp.astimezone(local.tzinfo)<=local:
                bulletin[str(r.get("id") or r.get("url"))]=r
    coverage=(f'Diario Oficial: cobertura parcial; {len(bulletin)} documentos identificados en los últimos siete días.' if bulletin else 'Diario Oficial: cobertura parcial; no se identificaron documentos en los últimos siete días.')
    months=("ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic")
    updated=f"{local.day} {months[local.month-1]} {local.year}, {local:%H:%M} h de Chile"
    body=f'''<!-- editorial-home:start --><section id="editorial-home" data-view="resumen" class="section" aria-labelledby="editorial-today-title"><div class="ts-daily-head"><div><p class="ts-kicker">ÚLTIMAS 24 HORAS · {e(updated)}</p><h2 id="editorial-today-title">Cambios recientes</h2></div><p class="ts-coverage-note">{e(coverage)}</p></div><div class="ts-home-items">{daily}</div><p class="ts-home-links"><a href="radar/">Ver todos los documentos del radar ↗</a> · <a href="calendario/">Consultar plazos ↗</a></p></section><!-- editorial-home:end -->'''
    page=site/"index.html"
    text=page.read_text(encoding="utf8")
    text=re.sub(r"<!-- editorial-home:start -->.*?<!-- editorial-home:end -->","",text,flags=re.S)
    placeholder=re.search(r'<section id="homepage-brief"[^>]*>.*?</section>',text,re.S)
    if placeholder:
        text=text[:placeholder.start()]+body+text[placeholder.end():]
    else:
        hero=re.search(r'<section class="hero"[^>]*>.*?</section>',text,re.S)
        if not hero:raise ValueError("Missing homepage hero anchor")
        text=text[:hero.end()]+body+text[hero.end():]
    atomic_text(page,text)



