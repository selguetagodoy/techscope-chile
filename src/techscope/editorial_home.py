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

def card(r):
    link=href(r.get("url"))
    if not link:return ""
    source=r.get("organization") or r.get("authority") or r.get("source_id")
    kind="Prensa / posición atribuida" if r.get("editorial_status")=="attributed_media" else "Selección editorial de prensa" if r.get("capture_method")=="manual_source_index" else "Fuente institucional"
    related="".join(f'<li><a href="{href(x.get("url"))}">{e(x.get("organization") or x.get("title"))}</a></li>' for x in r.get("related_coverage",[]) if href(x.get("url")))
    related=f'<details><summary>Otras fuentes</summary><ul>{related}</ul></details>' if related else ""
    return f'<article class="weekly-card"><p class="weekly-meta">{e(kind)} · {e(source)} · {e(str(r.get("published_at") or "")[:10])}</p><h3><a href="{link}" target="_blank" rel="noopener noreferrer">{e(r.get("title"))}</a></h3><p>{e(str(r.get("summary") or "")[:250])}</p>{related}</article>'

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

def media_rows(records,local):
    from .editorial import MEDIA_DOMAINS, chile_context
    start=local-timedelta(days=7)
    rows=[r for r in records if (r.get("source_id") in MEDIA_DOMAINS or str(r.get("source_id") or "").startswith(("press-","guild-"))) and (p:=publication_time(r)) and start<=p<=local and (r.get("editorial_status") in {"attributed_media","reviewed"} or r.get("capture_method")=="manual_source_index") and href(r.get("url")) and (chile_context(r) or r.get("capture_method")=="manual_source_index")]
    return ranked_editorial(rows,local)[:4]

def update_home(site,records,weekly,events,calendar,local):
    today=local.date()
    monday=today-timedelta(days=today.weekday())
    if today.weekday()==6:monday+=timedelta(days=7)
    day_records=[r for r in records if editorial_eligible(r) and (p:=publication_time(r)) and p.astimezone(local.tzinfo).date()==today and p<=local]
    ranked=ranked_editorial(day_records,local)
    recent=ranked or ranked_editorial([r for r in records if editorial_eligible(r) and (p:=publication_time(r)) and local-timedelta(days=7)<=p<=local],local)
    daily_title="Hoy en Chile" if ranked else "Actualidad reciente"
    daily="".join(card(r) for r in recent[:4]) or '<p class="empty-state">No se han incorporado novedades verificables con fecha de hoy. Consulta las claves de la semana.</p>'
    media="".join(card(r) for r in media_rows(records,local)) or '<p class="empty-state">No hay cobertura de prensa reciente incorporada en este corte.</p>'
    communication_ids={"minciencia-news","subtel-rss","anci-news","cplt-noticias","cmf-comunicados","contraloria-noticias","sernac-noticias","cne-prensa","segegob-noticias","economia-noticias","hacienda-noticias","gobierno-noticias"}
    communications=ranked_editorial([r for r in records if r.get("source_id") in communication_ids and r.get("record_type")=="noticia" and editorial_eligible(r) and (p:=publication_time(r)) and local-timedelta(days=7)<=p<=local],local)[:3]
    statements="".join(card(r) for r in communications) or '<p class="empty-state">No hay comunicados sectoriales recientes incorporados.</p>'
    body=f'''<!-- editorial-home:start --><section id="editorial-home" data-view="resumen" class="section" aria-labelledby="editorial-today-title"><div class="section-heading"><div><h2 id="editorial-today-title">{daily_title}</h2><p>Corte {today:%d/%m/%Y} · Actualidad política, regulatoria y sectorial</p></div><a href="radar/">Ver histórico</a></div><div class="weekly-list">{daily}</div><div class="section-heading"><div><h2>Agenda digital de la semana</h2><p>Congreso, consultas públicas y vencimientos.</p></div><div><a href="radar/?type=votacion">Votaciones</a> | <a href="radar/?type=indicacion">Indicaciones</a> | <a href="radar/?type=informe_legislativo">Informes</a> · <a href="calendario/">Calendario completo</a></div></div><div class="weekly-list">{agenda_html(events,calendar,monday,today)}</div><details><summary>Semana siguiente</summary><div class="weekly-list">{agenda_html(events,calendar,monday+timedelta(days=7),today)}</div></details><p class="weekly-meta"><a href="https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx">Cámara</a> · <a href="https://tramitacion.senado.cl/appsenado/index.php?ac=citacionesComision&amp;mo=comisiones&amp;tipo_consulta=1">Senado</a></p><div class="section-heading"><div><h2>Prensa y mercado</h2><p>Información atribuida a su fuente; distinta de los actos oficiales.</p></div><a href="radar/?scope=media">Ver prensa</a></div><div class="weekly-list">{media}</div><div class="section-heading"><div><h2>Declaraciones y agenda pública</h2><p>Comunicados institucionales y posiciones publicadas; no equivalen necesariamente a decisiones normativas.</p></div><a href="voces/">Voces del sector</a></div><div class="weekly-list">{statements}</div></section><!-- editorial-home:end -->'''
    p=site/"index.html"
    text=p.read_text(encoding="utf8")
    text=re.sub(r"<!-- editorial-home:start -->.*?<!-- editorial-home:end -->","",text,flags=re.S)
    marker='<section id="homepage-brief"' if '<section id="homepage-brief"' in text else '<section id="destacados"'
    if marker not in text:raise ValueError("Missing homepage editorial anchor")
    atomic_text(p,text.replace(marker,body+"\n    "+marker,1))

