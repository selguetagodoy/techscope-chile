"""Static pages for indexable views and permanent documentary citations."""
from hashlib import sha256
from html import escape, unescape
from pathlib import Path
import re
from .storage import SITE, atomic_text

BASE="https://selguetagodoy.github.io/techscope-chile/"
VIEWS={"radar":"radar","datos":"datos","licitaciones":"licitaciones","reportes":"reportes","fuentes":"fuentes","buscar":"buscar"}

def e(v): return escape(str(v or ""),quote=True)
def slug(record): return sha256(str(record.get("id","")).encode()).hexdigest()[:24]

def date_label(r):
    return ("Publicado: "+str(r["published_at"])[:10]) if r.get("published_at") else ("Sin fecha de publicación · detectado: "+str(r.get("first_seen_at") or "no informado")[:10])

def title_key(value):
    text=unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\W+", " ", text.casefold()).strip()

def card(r):
    badge='<p class="editorial-badge">Destacado editorial</p>' if r.get("editorial_status")=="reviewed" else ""
    href=r.get("url") if r.get("regulatory_item") else f"registro/{slug(r)}/"
    external=' target="_blank" rel="noopener noreferrer"' if r.get("regulatory_item") else ""
    return f'<article class="weekly-card"><div class="weekly-meta">{e(date_label(r))} · {e(r.get("organization"))}</div><a href="{e(href)}"{external}>{e(r.get("title"))}</a>{badge}</article>'

def replace_block(text,id,content):
    pattern=rf'(<div id="{id}"[^>]*>).*?(</div>\s*<!-- static:{id} -->)'
    if re.search(pattern,text,re.S): return re.sub(pattern,lambda m:m[1]+content+m[2],text,count=1,flags=re.S)
    pattern=rf'(<div id="{id}"[^>]*>).*?(</div>)'
    return re.sub(pattern,lambda m:m[1]+content+m[2]+f'<!-- static:{id} -->',text,count=1,flags=re.S)

def catalog_rows(items):
    return "".join(
        f'<tr><td><strong>{e(s.get("integration_status"))}</strong></td>'
        f'<td><a href="{e(s.get("url"))}" target="_blank" rel="noopener noreferrer">{e(s.get("name"))} ↗</a><small>{e(s.get("category"))} · {e(s.get("integration_status") or "Consultar cobertura")}</small> </td>'
        f'<td>{e(s.get("format"))}<p>{e(s.get("granularity"))}</p></td><td>{e(s.get("cadence"))}<p>{e(s.get("historical"))}</p></td>'
        f'<td><a href="{e(s.get("url"))}" target="_blank" rel="noopener noreferrer">Consultar fuente ↗</a></td><td>Según organismo</td></tr>'
        for s in items
    )

ROUTE_HEADING_IDS={"radar":"items-title","datos":"inclusion-title","licitaciones":"purchases-title","reportes":"report-title","fuentes":"coverage-title"}
def route_heading(page,view):
    """Promote the actual page title; the hidden homepage title is not the route's H1."""
    page=re.sub(r'<h1([^>]*)>(.*?)</h1>',r'<h2\1>\2</h2>',page,count=1,flags=re.S)
    if view=="buscar":
        pattern=r'<h2(\s*)>Buscar en TechScope</h2>'
    elif view in ROUTE_HEADING_IDS:
        pattern=r'<h2(\s+id="'+ROUTE_HEADING_IDS[view]+r'"[^>]*)>(.*?)</h2>'
        return re.sub(pattern,r'<h1\1 class="route-page-title">\2</h1>',page,count=1,flags=re.S)
    else:
        return page
    return re.sub(pattern,r'<h1 class="route-page-title">Buscar en TechScope</h1>',page,count=1)

def build_pages(records, weekly, status, stats):
    template=(SITE/"index.html").read_text(encoding="utf8")
    from .storage import read_json
    items=read_json(SITE/"data/source-catalog.json",{}).get("items",[])
    template=template.replace("Ver catastro de fuentes públicas y clasificación A / B / C (incluye fuentes no automatizadas)","Catálogo de fuentes públicas").replace("Automatización<select","Estado<select").replace('<option value="A">A · inmediata</option><option value="B">B · extracción adicional</option><option value="C">C · futura</option>','<option value="Activa">Activa</option><option value="Parcial">Parcial</option><option value="Manual">Manual</option>')
    if items:
        template=re.sub(r'(<tbody id="source-catalog-list">).*?(</tbody>)',lambda m:m[1]+catalog_rows(items)+m[2],template,count=1,flags=re.S)
    records=sorted(records,key=lambda r:str(r.get("published_at") or ""),reverse=True)
    official=[r for r in records if r.get("source_id")!="pisapapeles-rss" and not str(r.get("source_id") or "").startswith(("press-", "guild-")) and r.get("record_type")!="evento"]
    featured={r["id"] for r in weekly[:8]}
    recent=[r for r in official if r.get("published_at") and r["id"] not in featured][:3]
    from datetime import datetime, timezone, timedelta
    from .editorial import publication_time
    now=datetime.now(timezone.utc); recent_count=sum(1 for r in official if (t:=publication_time(r)) and now-timedelta(days=7)<=t<=now)
    cut=status.get("generated_at")
    from zoneinfo import ZoneInfo
    local_cut=datetime.fromisoformat(cut.replace("Z","+00:00")).astimezone(ZoneInfo("America/Santiago")) if cut else None
    source_rows=status.get("sources",[]);source_ok=sum(r.get("status")=="ok" for r in source_rows)
    metrics=[("Últimos 7 días",recent_count,"Publicación institucional fechada"),("Actos y normas",sum(r.get("record_type")=="norma" for r in official),"Documentos normativos indexados"),("Fuentes al día",f"{source_ok}/{len(source_rows)}","captura correcta en el último corte"),("Último corte",local_cut.strftime("%H:%M") if local_cut else "—",local_cut.strftime("%d-%m-%Y · hora Chile") if local_cut else "Sin fecha")]
    kpis="".join(f'<div class="executive-metric"><span>{e(k)}</span><strong>{e(v)}</strong><small>{e(n)}</small></div>' for k,v,n in metrics)
    template=re.sub(r'(<aside[^>]*id="executive-metrics"[^>]*>).*?(</aside>)',lambda m:m[1]+kpis+m[2],template,count=1,flags=re.S)
    template=replace_block(template,"radar-preview","".join(map(card,recent)))
    bulletin_block=re.search(r'<div id="home-do-cards"[^>]*>(.*?)</div>',template,re.S)
    bulletin_titles={title_key(t) for t in re.findall(r'<a\b[^>]*>(.*?)</a>',bulletin_block.group(1),re.S)} if bulletin_block else set()
    homepage_weekly=[r for r in weekly if title_key(r.get("title")) not in bulletin_titles]
    template=replace_block(template,"weekly-list","".join(map(card,homepage_weekly[:8])) or '<p class="empty-state">No hay destacados nuevos esta semana. Consulta el Boletín Oficial y el radar documental.</p>')
    template=replace_block(template,"record-list","".join(map(card,official[:25])))
    template=re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="Observatorio de economía digital: documentos oficiales, radar, estadísticas y fuentes de Chile."><meta property="og:title" content="TechScope Chile · Observatorio de Economía Digital"><meta property="og:description" content="Documentos, datos y regulación digital de Chile.">',template,count=1) if 'property="og:title"' not in template else template
    template=re.sub(r'<a class="source-link" id="header-update"[^>]*>.*?</a>',lambda m:m[0].split(">")[0]+">"+e("Actualizado: "+local_cut.strftime("%d-%m-%Y %H:%M")+" · hora Chile" if local_cut else "Información y fuentes")+"</a>",template,count=1)
    atomic_text(SITE/"index.html",template)
    for path,view in VIEWS.items():
        page=template.replace("<head>","<head><base href=\x22../\x22>")
        page=page.replace("<body>","<body data-default-view=\x22"+view+"\x22>")
        page=re.sub(r'<section([^>]*data-view="([^"]+)"[^>]*)>',lambda m:'<section'+re.sub(r'\s+hidden\b','',m[1])+(' hidden' if m[2]!=view else '')+'>',page)
        page=route_heading(page,view)
        atomic_text(SITE/path/"index.html",page)
    from .document_page import render_record
    for r in records:
        key=slug(r)
        atomic_text(SITE/"registro"/key/"index.html",render_record(r,key,BASE))
    # Withdraw static pages for records excluded by the quality gate.
    valid={slug(r) for r in records}
    for file in (SITE/"registro").glob("*/index.html"):
        if file.parent.name not in valid: file.unlink()
