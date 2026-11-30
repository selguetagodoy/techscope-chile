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
    source=r.get("organization") or r.get("authority") or r.get("source_id")
    kind="Prensa / posición atribuida" if r.get("editorial_status")=="attributed_media" else "Selección editorial de prensa" if r.get("capture_method")=="manual_source_index" else "Fuente institucional"
    related="".join(f'<li><a href="{href(x.get("url"))}">{e(x.get("organization") or x.get("title"))}</a></li>' for x in r.get("related_coverage",[]) if href(x.get("url")))
    related=f'<details><summary>Otras fuentes</summary><ul>{related}</ul></details>' if related else ""
    return f'<article class="weekly-card"><p class="weekly-meta">{e(kind)} · {e(source)} · {e(str(r.get("published_at") or "")[:10])}</p><h3><a href="{link}" target="_blank" rel="noopener noreferrer">{e(display_title(r.get("title")))}</a></h3><p>{e(str(r.get("summary") or "")[:250])}</p>{related}</article>'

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
    today=local.date()
    monday=today-timedelta(days=today.weekday())
    if today.weekday()==6:monday+=timedelta(days=7)
    day_records=[r for r in records if editorial_eligible(r) and (p:=publication_time(r)) and p.astimezone(local.tzinfo).date()==today and p<=local]
    ranked=ranked_editorial(day_records,local)
    recent=ranked or ranked_editorial([r for r in records if editorial_eligible(r) and (p:=publication_time(r)) and local-timedelta(days=7)<=p<=local],local)
    daily_title="Hoy en Chile" if ranked else "Actualidad reciente"
    daily="".join(card(r) for r in recent[:4]) or '<p class="empty-state">No se han incorporado novedades verificables con fecha de hoy. Consulta las claves de la semana.</p>'
    daily_keys={r.get("id") for r in recent[:4]}
    media="".join(card(r) for r in media_rows(records,local,daily_keys)) or '<p class="empty-state">No hay cobertura de prensa reciente incorporada en este corte.</p>'
    communication_ids={"minciencia-news","subtel-rss","anci-news","cplt-noticias","cmf-comunicados","contraloria-noticias","sernac-noticias","cne-prensa","segegob-noticias","economia-noticias","hacienda-noticias","gobierno-noticias","segpres-noticias"}
    communications=ranked_editorial([r for r in records if r.get("source_id") in communication_ids and r.get("id") not in daily_keys and r.get("record_type")=="noticia" and editorial_eligible(r) and (p:=publication_time(r)) and local-timedelta(days=7)<=p<=local],local)[:3]
    statements="".join(card(r) for r in communications) or '<p class="empty-state">No hay comunicados sectoriales recientes incorporados.</p>'
    explore="<nav class=\"premium-explore\" aria-label=\"Explorar TechScope\"><h2>Explorar observatorios</h2><div class=\"premium-explore-grid\"><a href=\"radar/\" class=\"premium-explore-item\" style=\"--item-accent:#087F80\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><circle cx=\"12\" cy=\"12\" r=\"9\"/><circle cx=\"12\" cy=\"12\" r=\"5\"/><path d=\"m12 12 7-7\"/></svg></span><span><strong>Radar regulatorio</strong><small>Normas y proyectos</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"calendario/\" class=\"premium-explore-item\" style=\"--item-accent:#A07B43\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"5\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M7 3v4m10-4v4M3 10h18\"/></svg></span><span><strong>Agenda</strong><small>Sesiones y plazos</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"ciberseguridad/\" class=\"premium-explore-item\" style=\"--item-accent:#315CA8\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z\"/><path d=\"m9 12 2 2 4-4\"/></svg></span><span><strong>Ciberseguridad</strong><small>Seguridad digital</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"ia-datos/\" class=\"premium-explore-item\" style=\"--item-accent:#7956AC\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"6\" y=\"6\" width=\"12\" height=\"12\" rx=\"2\"/><path d=\"M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3\"/></svg></span><span><strong>IA y datos</strong><small>Gobernanza y privacidad</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"economia-digital/\" class=\"premium-explore-item\" style=\"--item-accent:#278267\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M3 3v18h18M7 16l4-5 4 3 6-8\"/></svg></span><span><strong>Economía digital</strong><small>Mercados y plataformas</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"telecomunicaciones/\" class=\"premium-explore-item\" style=\"--item-accent:#087F80\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M12 8v13m-5 0h10M8 14a6 6 0 0 1 0-8m8 0a6 6 0 0 1 0 8\"/><circle cx=\"12\" cy=\"10\" r=\"2\"/></svg></span><span><strong>Telecomunicaciones</strong><small>Conectividad y espectro</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"data-centers/\" class=\"premium-explore-item\" style=\"--item-accent:#416480\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"3\" width=\"18\" height=\"8\" rx=\"2\"/><rect x=\"3\" y=\"13\" width=\"18\" height=\"8\" rx=\"2\"/><path d=\"M7 7h.01M7 17h.01M11 7h6m-6 10h6\"/></svg></span><span><strong>Data Centers</strong><small>Infraestructura digital</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"datos/\" class=\"premium-explore-item\" style=\"--item-accent:#407F79\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15\"/></svg></span><span><strong>Datos y atlas</strong><small>Estadísticas y territorio</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a></div></nav>"
    body=f'''<!-- editorial-home:start --><section id="editorial-home" data-view="resumen" class="section" aria-labelledby="editorial-today-title">{explore}<div class="premium-editorial-grid"><div class="premium-news"><div class="section-heading"><div><h2 id="editorial-today-title">{daily_title}</h2><p>Corte {today:%d/%m/%Y} · Actualidad política, regulatoria y sectorial</p></div><a href="radar/">Ver histórico</a></div><div class="weekly-list">{daily}</div></div><aside class="premium-agenda" aria-label="Agenda legislativa"><div class="section-heading"><div><h2>Agenda digital de la semana</h2><p>Congreso, consultas públicas y vencimientos.</p></div><div><a href="radar/?type=votacion">Votaciones</a> | <a href="radar/?type=indicacion">Indicaciones</a> | <a href="radar/?type=informe_legislativo">Informes</a> · <a href="calendario/">Calendario completo</a></div></div><div class="weekly-list">{agenda_html(events,calendar,monday,today)}</div><details><summary>Semana siguiente</summary><div class="weekly-list">{agenda_html(events,calendar,monday+timedelta(days=7),today)}</div></details><p class="weekly-meta"><a href="https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx">Cámara</a> · <a href="https://tramitacion.senado.cl/appsenado/index.php?ac=citacionesComision&amp;mo=comisiones&amp;tipo_consulta=1">Senado</a></p></aside></div><div class="section-heading"><div><h2>Prensa y mercado</h2><p>Información atribuida a su fuente; distinta de los actos oficiales.</p></div><a href="radar/?scope=media">Ver prensa</a></div><div class="weekly-list">{media}</div><div class="section-heading"><div><h2>Declaraciones y agenda pública</h2><p>Comunicados institucionales y posiciones publicadas; no equivalen necesariamente a decisiones normativas.</p></div><a href="voces/">Voces del sector</a></div><div class="weekly-list">{statements}</div></section><!-- editorial-home:end -->'''
    p=site/"index.html"
    text=p.read_text(encoding="utf8")
    text=re.sub(r"<!-- editorial-home:start -->.*?<!-- editorial-home:end -->","",text,flags=re.S)
    marker='<section id="homepage-brief"' if '<section id="homepage-brief"' in text else '<section id="destacados"'
    if marker not in text:raise ValueError("Missing homepage editorial anchor")
    atomic_text(p,text.replace(marker,body+"\n    "+marker,1))

