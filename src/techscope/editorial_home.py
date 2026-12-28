"""Server-rendered editorial home: same records, no additional fetch or manual dependency."""
from datetime import timedelta, date
from html import escape
from pathlib import Path
import re
from .editorial import editorial_eligible, ranked_editorial, publication_time, editorial_excerpt, exclude_covered, normalized, editorial_score
from .storage import atomic_text

def e(v):
    return escape(str(v or ""),quote=True)

def href(v):
    return e(v) if str(v or "").startswith(("https://","http://")) else ""

def display_title(value):
    """Remove duplicated lead-in dates and appended article text, preserving the source record."""
    title = str(value or "").strip()
    title = re.sub(r"^\d{2}/\d{2}/\d{4}\s+", "", title)
    match = re.search(r"\s+(?:El \d{1,2} de [a-záéíóú]+ de \d{4},|En los autos Rol\b)", title, flags=re.I)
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
    labels={"norma":"Norma","dictamen":"Dictamen","proyecto":"Proyecto","consulta":"Consulta","noticia":"Comunicado","alerta":"Alerta técnica","licitacion":"Compra pública","evento":"Hito"}
    kind="Prensa" if media else labels.get(str(r.get("record_type") or "").casefold(),"Documento")
    stamp=publication_time(r)
    if stamp:
        local=stamp.astimezone(ZoneInfo("America/Santiago"))
        months=("ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic")
        date_label=f"{local.day} {months[local.month-1]} {local.year}"
        if re.search(r"[T ]\d{2}:\d{2}",str(r.get("published_at") or "")) and not (r.get("source_id")=="camara-open-data" and "T00:00:00" in str(r.get("published_at") or "")):
            date_label+=f", {local:%H:%M} h de Chile"
    else:
        date_label="Fecha no confirmada"
    from .static_pages import editorial_title
    title=display_title(editorial_title(r))
    summary=str(r.get("summary") or "").strip()
    excerpt,truncated=editorial_excerpt(summary)
    follow_label="Fuente original"
    detail=(f'<p class="footnote">Extracto parcial.</p>' if truncated else "") if summary else ""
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
        meta=" · ".join(str(x) for x in (r.get("start_time"),re.sub(r"^de\s+", "", str(r.get("commission") or r.get("organization") or ""), flags=re.I)) if x)
        matter=r.get("citation") or r.get("summary") or r.get("evidence")
        details=[("Boletín",r.get("bulletin")),("Invitados",r.get("invited")),("Estado",r.get("status")),("Materia",matter)]
        detail="".join(f'<p><strong>{e(label)}:</strong> {e(value)}</p>' for label,value in details if value)
        project=""
        bulletin=str(r.get("bulletin") or "")
        if re.fullmatch(r"\d{4,5}-\d{2}",bulletin):
            project=f' · <a href="https://www.camara.cl/legislacion/ProyectosDeLey/tramitacion.aspx?prmBOLETIN={e(bulletin)}" target="_blank" rel="noopener noreferrer">Ver proyecto</a>'
        result.append(f'<details class="weekly-card"><summary><span class="weekly-meta">{e(meta)}</span><br><strong>{e(str(r.get("title") or "").replace("· de ", "· "))}</strong></summary>{detail}<p><a href="{href(r.get("url"))}" target="_blank" rel="noopener noreferrer">Consultar fuente oficial</a>{project}</p></details>')
    return f'<p class="weekly-meta agenda-day">{start:%d/%m}-{end:%d/%m} · {len(rows)} actividades registradas · sujetas a cambios</p>'+("".join(result) or '<p class="empty-state">No hay actividades futuras registradas para este período. Consulta las agendas oficiales.</p>')

def media_rows(records,local,exclude=()):
    from .editorial import MEDIA_DOMAINS, chile_context
    start=local-timedelta(days=7)
    rows=[r for r in records if r.get("id") not in exclude and (r.get("source_id") in MEDIA_DOMAINS or str(r.get("source_id") or "").startswith(("press-","guild-"))) and (p:=publication_time(r)) and start<=p<=local and (r.get("editorial_status") in {"attributed_media","reviewed"} or r.get("capture_method")=="manual_source_index") and href(r.get("url")) and (chile_context(r) or r.get("capture_method")=="manual_source_index")]
    return ranked_editorial(rows,local)[:4]

def highlight_topic(row):
    from .editorial import telecom_business
    title=normalized(row.get("title"))
    subject=normalized(title+" "+str(row.get("summary") or ""))
    if telecom_business(subject) and any(t in title for t in ("presidente","ministro","subsecretar","kast","gobierno")):return "business-policy"
    if telecom_business(subject) and any(t in title for t in ("venta","compra","adquisicion","accionistas","fusion","inversion")):return "business-transactions"
    if any(t in title for t in ("data center","centro de datos","datacenter")) and any(t in subject for t in ("transmision","conexion electrica","energia","suministro electrico")):return "digital-infrastructure-energy"
    for key,terms in (
        ("datacenters",("data center","centro de datos","datacenter")),
        ("privacy",("datos personales","proteccion de datos","privacidad")),
        ("ai",("inteligencia artificial","herramientas de ia","cumbre ia","ia en el trabajo")),
        ("competition",("apple","i-med","posicion dominante","competencia")),
        ("finance",("finanzas abiertas","medios de pago","fintech")),
        ("cyber",("malware","ciberseguridad","vulnerabilidad","fraudulent","deep web","datos de acceso")),
        ("telecom",("5g","espectro","telecomunicaciones","radiodifusion","conectividad","satelite")),
        ("digital",("digital","streaming","plataformas")),
    ):
        if any(t in title for t in terms):return key
    return row.get("regulatory_sector") or row.get("source_id") or "other"


def highlight_event(row):
    title=normalized(row.get("title"))
    # Explicit conservative event signatures: never merge unrelated legal milestones.
    if "apple" in title and ("posicion dominante" in title or "requerimiento" in title) and ("fne" in title or "tdlc" in title):return "apple-competition"
    if "liucura" in title and "5g" in title:return "liucura-5g"
    if "wom" in title and "santiago" in title and any(t in title for t in ("mipymes","casetas","municipalidad","turistas")):return "wom-santiago-convenio"
    return None


def political_relevance(row):
    """Relevance of a documented policy event, never an assessment of an actor or party."""
    title=normalized(row.get("title"))
    source=row.get("source_id") or ""
    kind=row.get("record_type")
    from .editorial import telecom_business
    digital=telecom_business(normalized(title+" "+str(row.get("summary") or ""))) or any(t in title for t in ("digital","inteligencia artificial","datos personales","proteccion de datos","telecomunic","conectividad","internet","5g","espectro","data center","ciberseguridad","finanzas abiertas","plataformas","tecnolog"))
    if not digital:return 0
    if kind in {"votacion","indicacion","informe_legislativo","proyecto"}:return 30
    if kind=="norma" and ("ley " in title or "decreto" in title):return 26
    government=source in {"gobierno-noticias","segpres-noticias","segegob-noticias","minciencia-news","hacienda-noticias","economia-noticias","subtel-rss"}
    action=any(t in title for t in ("president","ministro","ministra","subsecretar","gobierno","ejecutivo","congreso","senado","camara","comision","presupuesto","urgencia","reglamento","consulta publica","postulacion","acuerdo","inaugura","anuncia"))
    return 24 if government and action else 16 if action else 0


def strategic_relevance(row):
    """Elevate consequential business decisions and infrastructure bottlenecks."""
    topic=highlight_topic(row)
    title=normalized(row.get("title"))
    if topic=="business-transactions" and any(t in title for t in ("aprueba","acuerda","adquisicion","venta","fusion")):return 22
    if topic=="business-policy":return 18
    if topic=="digital-infrastructure-energy":return 18
    if row.get("record_type")=="alerta":return -14
    if "black friday" in title and row.get("record_type")=="noticia":return -12
    return 0


def weekly_highlights(rows, limit=10, now=None):
    """Balanced selection from the ranked, verified seven-day corpus."""
    if now is not None:
        rows=sorted(rows,key=lambda r:((publication_time(r).astimezone(now.tzinfo).date() if publication_time(r) else date.min),editorial_score(r,now)+political_relevance(r)+strategic_relevance(r)),reverse=True)
    chosen=[];remaining=[];topics=set();events=set();alerts=0
    for row in rows:
        title=normalized(row.get("title"))
        if row.get("source_id")=="pisapapeles-rss" and any(t in title for t in ("smartphone","catalogo","review","unboxing")):continue
        topic=highlight_topic(row);event=highlight_event(row)
        if event and event in events:continue
        if row.get("record_type")=="alerta" and alerts>=1:continue
        if topic in topics:remaining.append(row);continue
        chosen.append(row);topics.add(topic)
        if event:events.add(event)
        if row.get("record_type")=="alerta":alerts+=1
        if len(chosen)>=limit:return chosen
    for row in remaining:
        event=highlight_event(row)
        if event and event in events:continue
        if row.get("record_type")=="alerta" and alerts>=1:continue
        chosen.append(row)
        if event:events.add(event)
        if row.get("record_type")=="alerta":alerts+=1
        if len(chosen)>=limit:break
    return chosen


def verified_home(site, today):
    """Show recently reviewed regulatory records without treating review as a new event."""
    from .storage import DATA, read_json
    rows = read_json(DATA / "curated/regulatory_framework.json", []) or []
    unique = {}
    for row in rows:
        key = str(row.get("id") or "")
        checked = str(row.get("verified_on") or "")[:10]
        if not key or not href(row.get("url")) or not checked:
            continue
        try:
            checked_day = date.fromisoformat(checked)
        except ValueError:
            continue
        if checked_day <= today:
            unique.setdefault(key, (checked_day, row))
    ordered = sorted(unique.values(), key=lambda pair: pair[0], reverse=True)
    recent = [(checked, row) for checked, row in ordered if checked >= today - timedelta(days=7)][:5]
    if not recent:
        return ""
    cards = []
    for checked, row in recent:
        date_value = str(row.get("date") or "")[:10]
        meta = f"Revisión {checked:%d/%m/%Y} · {row.get('authority') or 'Fuente oficial'}"
        if date_value:
            meta += f" · Acto {date_value}"
        status = str(row.get("status") or "")
        cards.append(f'<article class="ts-editorial-item"><p class="ts-meta">{e(meta)}</p><h3><a href="{href(row.get("url"))}" target="_blank" rel="noopener noreferrer">{e(row.get("title"))}</a></h3><p>{e(status)}</p><p class="ts-follow-source"><a href="{href(row.get("url"))}" target="_blank" rel="noopener noreferrer">Fuente original ↗</a></p></article>')
    return f'<div class="section-heading"><div><h2>Actualización regulatoria verificada</h2><p>{len(unique)} fichas verificadas en el marco regulatorio. Fecha de revisión distinta de la del acto.</p></div><a href="radar/">Ver radar</a></div><div class="ts-home-items">{"".join(cards)}</div>'

def monthly_home(records, local):
    """Monthly editorial view, grouped by actual event/publication date, never review date."""
    from .storage import DATA, read_json
    curated = read_json(DATA / "curated/regulatory_framework.json", []) or []
    today = local.date()
    names = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
    months = []
    anchor = today.replace(day=1)
    for _ in range(6):
        months.append(anchor)
        anchor = (anchor - timedelta(days=1)).replace(day=1)
    eligible = []
    for row in records:
        stamp = publication_time(row)
        if stamp and stamp <= local and editorial_eligible(row) and href(row.get("url")):
            eligible.append((stamp.astimezone(local.tzinfo).date(), row))
    verified = {}
    for row in curated:
        key = str(row.get("id") or "")
        raw = str(row.get("publication_date") or row.get("date") or "")[:10]
        try:
            day = date.fromisoformat(raw)
        except ValueError:
            continue
        if key and day <= today and href(row.get("url")):
            verified.setdefault(key, (day, row))
    options = []
    panels = []
    for start in months:
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        cutoff = min(end, today)
        key = start.strftime("%Y-%m")
        label = f"{names[start.month-1].capitalize()} {start.year}"
        options.append(f'<option value="{key}">{e(label)}</option>')
        official = sorted([(day,row) for day,row in verified.values() if start <= day <= cutoff], key=lambda x:x[0], reverse=True)
        cards = []
        urls = set()
        for day,row in official:
            url = href(row.get("url"))
            urls.add(str(row.get("url")))
            stamp = "Publicación" if row.get("publication_date") else "Acto / antecedente"
            cards.append(f'<article class="ts-editorial-item"><p class="ts-meta">{stamp} {day:%d/%m/%Y} · {e(row.get("authority"))}</p><h3><a href="{url}" target="_blank" rel="noopener noreferrer">{e(row.get("title"))}</a></h3><p>{e(row.get("status"))}</p><p class="ts-follow-source"><a href="{url}" target="_blank" rel="noopener noreferrer">Fuente original ↗</a></p></article>')
        month_rows = [r for day,r in eligible if start <= day <= cutoff and r.get("url") not in urls]
        ranked = ranked_editorial(month_rows, local)
        chosen = weekly_highlights(ranked, 18, local)
        chosen.sort(key=lambda r: publication_time(r).astimezone(local.tzinfo), reverse=True)
        extra = "".join(card(r) for r in chosen)
        official_html = "".join(cards) or '<p class="empty-state">No hay fichas verificadas en este mes.</p>'
        extra = extra or '<p class="empty-state">No hay destaques adicionales identificados para este mes.</p>'
        panels.append(f'<section data-month-panel="{key}" aria-label="{e(label)}"><p class="footnote">Del {start:%d/%m/%Y} al {cutoff:%d/%m/%Y} · {len(official)} fichas verificadas por fecha del acto o publicación. Cobertura según fuentes disponibles.</p><h3>Marco regulatorio del mes</h3><div class="ts-home-items">{official_html}</div><h3>Destaques adicionales del mes</h3><div class="ts-home-items">{extra}</div><p class="ts-home-links"><a href="radar/?from={start.isoformat()}&amp;to={cutoff.isoformat()}">Consultar todos los registros del período ↗</a></p></section>')
    return f'<div id="editorial-month" data-period-panel="month"><label for="editorial-month-select">Seleccionar mes</label> <select id="editorial-month-select">{"".join(options)}</select>{"".join(panels)}</div>'


def period_tabs():
    return '<nav class="regulatory-shortcuts" aria-label="Período de actualidad"><button type="button" class="quiet-button" data-period="week" aria-controls="editorial-week" aria-pressed="true">Semana</button> <button type="button" class="quiet-button" data-period="month" aria-controls="editorial-month" aria-pressed="false">Mes</button></nav>'


def period_script():
    return """<script>(function(){
const buttons=[...document.querySelectorAll('[data-period]')], week=document.getElementById('editorial-week'), month=document.getElementById('editorial-month'), select=document.getElementById('editorial-month-select');
if(!week||!month||!select)return;
const panels=[...month.querySelectorAll('[data-month-panel]')], title=document.getElementById('editorial-today-title'), intro=title?.nextElementSibling, weeklyIntro=intro?.textContent;
function chooseMonth(){panels.forEach(p=>{p.hidden=p.dataset.monthPanel!==select.value;});}
function choosePeriod(which){week.hidden=which!=='week';month.hidden=which!=='month';buttons.forEach(b=>{const active=b.dataset.period===which;b.setAttribute('aria-pressed',String(active));b.classList.toggle('button',active);b.classList.toggle('quiet-button',!active);});if(title)title.textContent=which==='month'?'Lo destacado del mes':'Lo destacado de la semana';if(intro)intro.textContent=which==='month'?'Marco regulatorio, actividad legislativa y novedades del ecosistema digital por mes calendario.':weeklyIntro;chooseMonth();}
buttons.forEach(b=>b.addEventListener('click',()=>{choosePeriod(b.dataset.period);history.replaceState(history.state,'',b.dataset.period==='month'?'#mes':'#editorial-home');}));
select.addEventListener('change',chooseMonth);
choosePeriod(location.hash==='#mes'?'month':'week');
})();</script>"""


def update_home(site,records,weekly,events,calendar,local):
    today=local.date()
    monday=today-timedelta(days=today.weekday())
    week_start=local-timedelta(days=7)
    recent=ranked_editorial([r for r in records if editorial_eligible(r) and (stamp:=publication_time(r)) and week_start<=stamp<=local and href(r.get("url"))],local)
    bulletin={}
    for r in records:
        if r.get("source_id")=="diario-oficial" or "diariooficial.interior.gob.cl" in str(r.get("url") or "").casefold():
            stamp=publication_time(r)
            if stamp and week_start<=stamp<=local and href(r.get("url")):
                bulletin[str(r.get("id") or r.get("url"))]=r
    bulletin_rows=ranked_editorial(list(bulletin.values()),local)
    official_rows=bulletin_rows[:4]
    # Highlights are always a rolling seven-day selection, even on busy days.
    # Important policy decisions may lead the edition, including official laws.
    remaining=exclude_covered(recent,[r for r in official_rows if not political_relevance(r)])
    month_view=monthly_home(records,local)
    chosen=weekly_highlights(remaining,12,local)
    chosen.sort(key=lambda r: publication_time(r).astimezone(local.tzinfo).date() if publication_time(r) else date.min, reverse=True)
    official_rows=exclude_covered(official_rows,chosen)
    title="Lo destacado de la semana"
    period=f"{week_start:%d/%m} al {today:%d/%m/%Y} | Agenda política, decisiones regulatorias, actividad legislativa y novedades del ecosistema digital."
    daily="".join(card(r) for r in chosen) or '<p class="empty-state">Sin novedades verificables en los últimos siete días. Consulta el histórico.</p>'
    covered=official_rows+chosen
    covered_events={highlight_event(r) for r in chosen if highlight_event(r)}
    recent=[r for r in recent if not highlight_event(r) or highlight_event(r) not in covered_events]
    records=[r for r in records if not highlight_event(r) or highlight_event(r) not in covered_events]
    media_selected=media_rows(exclude_covered(records,covered),local)
    covered+=media_selected
    official="".join(card(r) for r in official_rows) or '<p class="empty-state">Sin documentos identificados en este corte de siete días.</p>'
    coverage=f"Diario Oficial: cobertura parcial; {len(bulletin)} documentos identificados en los últimos siete días."
    media="".join(card(r) for r in media_selected) or '<p class="empty-state">Sin nuevas noticias atribuidas a medios en este corte.</p>'
    communication_ids={"minciencia-news","subtel-rss","anci-news","cplt-noticias","cmf-comunicados","contraloria-noticias","sernac-noticias","cne-prensa","segegob-noticias","economia-noticias","hacienda-noticias","gobierno-noticias","segpres-noticias"}
    communications=exclude_covered([r for r in recent if r.get("source_id") in communication_ids and r.get("record_type")=="noticia"],covered)[:4]
    covered+=communications
    weekly_cards="".join(card(r) for r in exclude_covered(recent,covered)[:6])
    statements="".join(card(r) for r in communications) or '<p class="empty-state">Consulta los comunicados y declaraciones ya indexados en Voces del ecosistema.</p>'
    updated=f"{today:%d/%m/%Y}, {local:%H:%M} h de Chile"
    explore="<nav class=\"premium-explore\" aria-label=\"Explorar TechScope\"><h2>Explorar observatorios</h2><div class=\"premium-explore-grid\"><a href=\"radar/\" class=\"premium-explore-item\" style=\"--item-accent:#087F80\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><circle cx=\"12\" cy=\"12\" r=\"9\"/><circle cx=\"12\" cy=\"12\" r=\"5\"/><path d=\"m12 12 7-7\"/></svg></span><span><strong>Radar regulatorio</strong><small>Normas y proyectos</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"calendario/\" class=\"premium-explore-item\" style=\"--item-accent:#A07B43\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"5\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"M7 3v4m10-4v4M3 10h18\"/></svg></span><span><strong>Agenda</strong><small>Sesiones y plazos</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"ciberseguridad/\" class=\"premium-explore-item\" style=\"--item-accent:#315CA8\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z\"/><path d=\"m9 12 2 2 4-4\"/></svg></span><span><strong>Ciberseguridad</strong><small>Seguridad digital</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"ia-datos/\" class=\"premium-explore-item\" style=\"--item-accent:#7956AC\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"6\" y=\"6\" width=\"12\" height=\"12\" rx=\"2\"/><path d=\"M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3\"/></svg></span><span><strong>IA y datos</strong><small>Gobernanza y privacidad</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"economia-digital/\" class=\"premium-explore-item\" style=\"--item-accent:#278267\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M3 3v18h18M7 16l4-5 4 3 6-8\"/></svg></span><span><strong>Economía digital</strong><small>Mercados y plataformas</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"telecomunicaciones/\" class=\"premium-explore-item\" style=\"--item-accent:#087F80\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M12 8v13m-5 0h10M8 14a6 6 0 0 1 0-8m8 0a6 6 0 0 1 0 8\"/><circle cx=\"12\" cy=\"10\" r=\"2\"/></svg></span><span><strong>Telecomunicaciones</strong><small>Conectividad y espectro</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"inteligencia-empresarial/\" class=\"premium-explore-item\" style=\"--item-accent:#A07B43\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"7\" width=\"18\" height=\"14\" rx=\"2\"/><path d=\"M8 7V3h8v4M3 12h18\"/></svg></span><span><strong>Inteligencia empresarial</strong><small>Capital y movimientos corporativos</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"data-centers/\" class=\"premium-explore-item\" style=\"--item-accent:#416480\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><rect x=\"3\" y=\"3\" width=\"18\" height=\"8\" rx=\"2\"/><rect x=\"3\" y=\"13\" width=\"18\" height=\"8\" rx=\"2\"/><path d=\"M7 7h.01M7 17h.01M11 7h6m-6 10h6\"/></svg></span><span><strong>Data Centers</strong><small>Infraestructura digital</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a><a href=\"datos/\" class=\"premium-explore-item\" style=\"--item-accent:#407F79\"><span class=\"premium-icon\"><svg viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15\"/></svg></span><span><strong>Datos y atlas</strong><small>Estadísticas y territorio</small></span><svg class=\"premium-arrow\" viewBox=\"0 0 24 24\" aria-hidden=\"true\"><path d=\"M9 18l6-6-6-6\"/></svg></a></div></nav>"
    explore=explore.replace('</div></nav>',"<a href=\"homologaciones/\" class=\"premium-explore-item\" style=\"--item-accent:#89602C\"><span><strong>Homologaciones</strong><small>Normas técnicas y equipos</small></span></a><a href=\"boletin-oficial/\" class=\"premium-explore-item\" style=\"--item-accent:#A07B43\"><span><strong>Boletín Oficial</strong><small>Publicaciones verificables</small></span></a><a href=\"voces/\" class=\"premium-explore-item\" style=\"--item-accent:#7956AC\"><span><strong>Voces del ecosistema</strong><small>Declaraciones y comunicados</small></span></a><a href=\"reportes/\" class=\"premium-explore-item\" style=\"--item-accent:#416480\"><span><strong>Reportes</strong><small>Ediciones y archivo</small></span></a>"+'</div></nav>')
    body=f'''<!-- editorial-home:start --><section id="editorial-home" data-view="resumen" class="section" aria-labelledby="editorial-today-title"><div class="premium-editorial-grid"><div class="premium-news"><div class="ts-daily-head"><div><p class="ts-kicker">CORTE · {e(updated)}</p><h2 id="editorial-today-title">{e(title)}</h2><p>{e(period)}</p></div></div>{period_tabs()}<div id="editorial-week" data-period-panel="week">{verified_home(site,today)}<div class="ts-home-items weekly-highlights">{daily}</div><p class="ts-home-links"><a href="radar/">Ver radar completo ↗</a></p></div>{month_view}{period_script()}</div><aside class="premium-agenda" aria-label="Agenda legislativa"><div class="section-heading"><div><h2>Agenda digital de la semana</h2><p>Congreso, consultas y plazos</p></div><a href="calendario/">Calendario completo</a></div><div class="weekly-list">{agenda_html(events,calendar,monday,today)}</div><details><summary>Semana siguiente</summary><div class="weekly-list">{agenda_html(events,calendar,monday+timedelta(days=7),today)}</div></details><p class="ts-home-links"><a href="https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx">Cámara</a><a href="https://tramitacion.senado.cl/appsenado/index.php?ac=citacionesComision&amp;mo=comisiones&amp;tipo_consulta=1">Senado</a></p></aside></div>{explore}<div class="section-heading"><div><h2>Boletín Oficial</h2><p>{e(coverage)}</p></div><a href="boletin-oficial/">Ver publicaciones</a></div><div class="ts-home-items">{official}</div><div class="section-heading"><div><h2>Otras novedades regulatorias</h2><p>Selección documental adicional</p></div><a href="radar/">Ver histórico</a></div><div class="ts-home-items">{weekly_cards or '<p class="empty-state">Las claves disponibles se muestran en actualidad y Boletín Oficial.</p>'}</div><div class="section-heading"><div><h2>Prensa y mercado</h2><p>Información atribuida a medios, distinta de los actos oficiales.</p></div><a href="radar/?scope=media">Ver prensa</a></div><div class="ts-home-items">{media}</div><div class="section-heading"><div><h2>Declaraciones y agenda pública</h2><p>Comunicados y posiciones institucionales.</p></div><a href="voces/">Voces del ecosistema</a></div><div class="ts-home-items">{statements}</div><div class="section-heading"><h2>Datos e inteligencia territorial</h2></div><div class="premium-explore-grid"><a class="premium-explore-item" href="dashboard/"><strong>Dashboard ejecutivo</strong></a><a class="premium-explore-item" href="datos/"><strong>Series y atlas digital</strong></a><a class="premium-explore-item" href="territorio/"><strong>Fichas territoriales</strong></a><a class="premium-explore-item" href="comparador/"><strong>Comparador histórico</strong></a><a class="premium-explore-item" href="licitaciones/"><strong>Compras públicas</strong></a></div></section><!-- editorial-home:end -->'''
    from .dark_signal import enrich_home
    body=enrich_home(body, site)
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
