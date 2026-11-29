"""Static pages for indexable views and permanent documentary citations."""
from hashlib import sha256
from html import escape
from pathlib import Path
import re
from .storage import SITE, atomic_text

BASE="https://selguetagodoy.github.io/techscope-chile/"
VIEWS={"radar":"radar","datos":"datos","licitaciones":"licitaciones","reportes":"reportes","fuentes":"fuentes","buscar":"buscar"}

def e(v): return escape(str(v or ""),quote=True)
def slug(record): return sha256(str(record.get("id","")).encode()).hexdigest()[:24]

def date_label(r):
    return ("Publicado: "+str(r["published_at"])[:10]) if r.get("published_at") else ("Sin fecha de publicación · detectado: "+str(r.get("first_seen_at") or "no informado")[:10])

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
        f'<tr><td><span class="class-badge class-{e(s.get("automation_class"))}">{e(s.get("automation_class"))}</span><small>{e(s.get("priority"))}</small></td>'
        f'<td><a href="{e(s.get("url"))}" target="_blank" rel="noopener noreferrer">{e(s.get("name"))} ↗</a><small>{e(s.get("category"))} · {e(s.get("integration_status") or "Consultar cobertura")}</small><p>{e(s.get("detail"))}</p></td>'
        f'<td>{e(s.get("format"))}<p>{e(s.get("granularity"))}</p></td><td>{e(s.get("cadence"))}<p>{e(s.get("historical"))}</p></td>'
        f'<td>{e(s.get("method"))}<p>{e(s.get("access"))}</p></td><td>{e(s.get("restrictions"))}</td></tr>'
        for s in items
    )

def build_pages(records, weekly, status, stats):
    template=(SITE/"index.html").read_text(encoding="utf8")
    from .storage import read_json
    items=read_json(SITE/"data/source-catalog.json",{}).get("items",[])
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
    metrics=[("Últimos 7 días",recent_count,"Publicación institucional fechada"),("Actos y normas",sum(r.get("record_type")=="norma" for r in official),"Documentos normativos indexados"),("Fuentes monitoreadas",len(status.get("sources",[])),"Fuentes configuradas"),("Último corte",local_cut.strftime("%H:%M") if local_cut else "—",local_cut.strftime("%d-%m-%Y · hora Chile") if local_cut else "Sin fecha")]
    kpis="".join(f'<div class="executive-metric"><span>{e(k)}</span><strong>{e(v)}</strong><small>{e(n)}</small></div>' for k,v,n in metrics)
    template=re.sub(r'(<aside[^>]*id="executive-metrics"[^>]*>).*?(</aside>)',lambda m:m[1]+kpis+m[2],template,count=1,flags=re.S)
    template=replace_block(template,"radar-preview","".join(map(card,recent)))
    template=replace_block(template,"weekly-list","".join(map(card,weekly[:8])) or '<p class="empty-state">No hay destacados con revisión editorial y fecha confirmada. Consulta el radar documental.</p>')
    template=replace_block(template,"record-list","".join(map(card,official[:25])))
    template=re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="Observatorio de economía digital: documentos oficiales, radar, estadísticas y fuentes de Chile."><meta property="og:title" content="TechScope Chile · Observatorio de Economía Digital"><meta property="og:description" content="Documentos, datos y regulación digital de Chile.">',template,count=1) if 'property="og:title"' not in template else template
    template=re.sub(r'<a class="source-link" id="header-update"[^>]*>.*?</a>',lambda m:m[0].split(">")[0]+">"+e("Actualizado: "+local_cut.strftime("%d-%m-%Y %H:%M")+" · hora Chile" if local_cut else "Información y fuentes")+"</a>",template,count=1)
    atomic_text(SITE/"index.html",template)
    for path,view in VIEWS.items():
        page=template.replace("<head>","<head><base href=\x22../\x22>")
        page=page.replace("<body>","<body data-default-view=\x22"+view+"\x22>")
        page=re.sub(r'<section([^>]*data-view="([^"]+)"[^>]*)>',lambda m:'<section'+re.sub(r'\s+hidden\b','',m[1])+(' hidden' if m[2]!=view else '')+'>',page)
        atomic_text(SITE/path/"index.html",page)
    for r in records:
        key=slug(r); title=e(r.get("title")); url=e(r.get("url"))
        attachments = "".join('<li><a href="'+e(a.get("url"))+'">'+e(a.get("title"))+'</a></li>' for a in r.get("attachments",[]))
        attachment_block = "<h2>Documentos asociados</h2><ul>"+attachments+"</ul>" if attachments else ""
        atomic_text(SITE/"registro"/key/"index.html",f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · TechScope Chile</title><meta property="og:title" content="{title}"><meta property="og:url" content="{BASE}registro/{key}/"><link rel="canonical" href="{BASE}registro/{key}/"><link rel="stylesheet" href="../../assets/styles.css"></head><body><main class="wrap section"><a href="../../radar/">← Radar documental</a><h1>{title}</h1><p>{e(date_label(r))} · {e(r.get("organization"))}</p><p class="semantic-status">{e("Revisión editorial completada" if r.get("editorial_status")=="reviewed" else "Fuente oficial · validación automática" if r.get("editorial_status")=="source_validated" else "Pendiente de revisión editorial · clasificación automática")}</p><h2>Documento indexado</h2><p>{e(r.get("summary") or "Consulta el documento original.")}</p><p><a href="{url}" rel="noopener noreferrer">Fuente original ↗</a></p>{attachment_block}<p class="footnote">La validación automática no equivale a revisión editorial humana.</p></main></body></html>')
    # Withdraw static pages for records excluded by the quality gate.
    valid={slug(r) for r in records}
    for file in (SITE/"registro").glob("*/index.html"):
        if file.parent.name not in valid: file.unlink()
