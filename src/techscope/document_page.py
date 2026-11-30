"""Permanent, accessible documentary record pages; no inference of legal status."""
from html import escape
from urllib.parse import urlsplit
from .navigation import header
from .static_pages import editorial_title, readable_date

VERSION = "20261130-premium31"
TYPES={"indicacion":"Indicaciones legislativas","informe_legislativo":"Informe legislativo","votacion":"Votación legislativa","dictamen":"Dictamen de Contraloría","norma":"Normativa","proyecto":"Proyecto legislativo","consulta":"Consulta pública","noticia":"Noticia o comunicado","alerta":"Alerta técnica","licitacion":"Compra pública","evento":"Evento"}
def e(v): return escape(str(v or ""),quote=True)
def safe_url(v):
    if not isinstance(v,str): return ""
    try:
        p=urlsplit(v)
        return v if p.scheme in ("http","https") and p.netloc else ""
    except ValueError: return ""
def row(label,value):
    return f'<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>' if value else ""
def render_record(r,key,base,overrides=None):
    display_title=editorial_title(r,overrides)
    title=e(display_title or "Documento indexado")
    official_title=e(r.get("title"))
    url=safe_url(r.get("url"))
    org=e(r.get("organization") or "Organismo no informado")
    typ=TYPES.get(r.get("record_type"),"Documento")
    source=str(r.get("source_id") or "")
    media=source.startswith(("press-","guild-")) or source=="pisapapeles-rss"
    scope="Prensa y mercado" if media else "Registro institucional"
    state=r.get("editorial_status")
    status={"reviewed":"Revisión editorial completada","source_validated":"Fuente validada automáticamente","pending_review":"Pendiente de revisión editorial","attributed_media":"Información atribuida a su medio; no equivale a verificación del hecho"}.get(state,"Estado de revisión no informado")
    pub=readable_date(r.get("published_at")) if r.get("published_at") else ""
    seen=readable_date(r.get("first_seen_at")) if r.get("first_seen_at") else ""
    dates=row("Publicación",pub or "Sin fecha confirmada")+row("Primera detección",seen)+row("Última detección",readable_date(r.get("last_seen_at")) if r.get("last_seen_at") else "")
    fields="".join(row(label,r.get(field)) for label,field in (("Fecha de emisión","document_date"),("Boletín","bulletin"),("Identificador oficial","official_identifier"),("Tipo de instrumento","instrument_type"),("Número de norma","norm_number"),("Etapa informada","stage"),("Urgencia informada","urgency"),("Estado informado","status"),("Fecha de evento","event_date"),("Inicio de vigencia","validity_start"),("Cierre","closing_at"),("Base de fecha","date_basis"),("Método de captura","capture_method"),("Fecha y hora de captura original (UTC)","browser_capture_at")))
    refs=[]; used={url}
    for field in ("attachments","related_documents","related_links"):
        for a in r.get(field) or []:
            if not isinstance(a,dict): continue
            link=safe_url(a.get("url"))
            if not link or link in used: continue
            used.add(link)
            label=a.get("title") or "Documento asociado"
            if label==link: label="Documento asociado"
            refs.append(f'<li><a href="{e(link)}" target="_blank" rel="noopener noreferrer">{e(label)} ↗</a></li>')
    for label,field in (("Página consultada","retrieved_from"),("Índice oficial","official_index_url"),("Tramitación oficial","official_tramitacion_url"),("Versión del documento","version_url")):
        link=safe_url(r.get(field))
        if link and link not in used:
            used.add(link);refs.append(f'<li><a href="{e(link)}" target="_blank" rel="noopener noreferrer">{label} ↗</a></li>')
    associated='<section class="document-panel"><h2>Documentos y enlaces asociados</h2><ul class="document-links">'+''.join(refs)+'</ul></section>' if refs else ""
    primary=f'<a class="button document-primary" href="{e(url)}" target="_blank" rel="noopener noreferrer">Abrir fuente original ↗</a>' if url else '<p>Enlace original no disponible.</p>'
    canon=base+"registro/"+key+"/"
    summary=e(r.get("summary") or "No hay resumen disponible. Consulta la fuente original.")
    cite=e(f'{r.get("organization") or "TechScope Chile"}. ({pub or "s. f."}). {display_title or "Documento indexado"}. {url or canon}')
    official_subtitle=f'<p class="official-title">Título de la fuente: {official_title}</p>' if display_title!=r.get("title") else ""
    description=e((r.get("summary") or f'{display_title} · documento de {r.get("organization") or "fuente no informada"}. Consulta la fuente oficial y sus fechas.').strip()[:220])
    return f'''<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · TechScope Chile</title><meta name="description" content="{description}"><meta property="og:title" content="{title}"><meta property="og:description" content="{description}"><meta property="og:url" content="{canon}"><meta property="og:image" content="{base}assets/og/radar.png"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{base}assets/og/radar.png"><link rel="canonical" href="{canon}"><link rel="stylesheet" href="../../assets/styles.css?v=20261130-premium31"><link rel="stylesheet" href="../../assets/fonts.css"><link rel="icon" type="image/svg+xml" href="../../assets/brand.svg"></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header("../../","radar").replace(">T</span>",'><img src="../../assets/brand.svg" alt="" width="44" height="44"></span>')}<main id="main" class="wrap document-page"><nav class="breadcrumb" aria-label="Ruta"><a href="../../">Inicio</a> / <a href="../../radar/{'?scope=media' if media else ''}">Radar</a> / Ficha documental</nav><article><div class="document-hero"><p class="document-kicker">{e(scope)} · {e(typ)}</p><h1>{title}</h1>{official_subtitle}<p class="document-org">{org}</p><p class="document-review">{e(status)}</p>{primary}</div><div class="document-grid"><div><section class="document-panel"><h2>Contenido indexado</h2><p class="document-summary">{summary}</p><p class="footnote">El texto indexado no sustituye el documento original ni determina por sí mismo su vigencia.</p></section>{associated}<section class="document-panel"><h2>Referencia documental</h2><p class="document-citation">{cite}</p><p><a href="{canon}">Enlace permanente de esta ficha</a></p></section></div><aside class="document-panel document-facts"><h2>Datos de trazabilidad</h2><dl>{row("Tipo",typ)}{row("Organismo",r.get("organization"))}{dates}{fields}</dl></aside></div></article><footer class="identity-footer"><div><strong>TechScope Chile</strong><p>Proyecto independiente · Sebastián Elgueta Godoy. La validación automática no equivale a revisión humana.</p></div><nav aria-label="Enlaces del proyecto"><a href="https://cl.linkedin.com/in/sebastian-elgueta-godoy" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a><a href="mailto:e.elguetagodoy@gmail.com">e.elguetagodoy@gmail.com</a><a href="https://selguetagodoy.github.io/bio-en.html" target="_blank" rel="noopener noreferrer">Perfil del creador ↗</a><a href="../../fuentes/">Fuentes y metodología</a><a href="../../radar/">Volver al radar</a></nav></footer></main><script src="../../assets/navigation.js?v=20261130-premium31" defer></script></body></html>'''
