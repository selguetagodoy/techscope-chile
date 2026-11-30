"""Separate official documentary coverage from curated public statements."""
from .storage import SITE, DATA, read_json, atomic_json, atomic_text
from .static_pages import e, replace_block
from .navigation import header, nav
from urllib.parse import urlsplit
from collections import defaultdict
import re

def valid_url(url):
    p=urlsplit(str(url or ""))
    return p.scheme=="https" and bool(p.hostname)

def bulletin_records(records):
    return sorted([r for r in records if r.get("source_id")=="diario-oficial" and r.get("published_at") and valid_url(r.get("url"))], key=lambda r:r["published_at"],reverse=True)

def bulletin_card(r):
    from .static_pages import editorial_title
    date = str(r["published_at"])[:10]
    meta = " · ".join(str(v) for v in (date, r.get("cve") or "Diario Oficial", r.get("organization"), r.get("gazette_section")) if v)
    return f'<article class="weekly-card"><p class="weekly-meta">{e(meta)}</p><a href="{e(r["url"])}" target="_blank" rel="noopener noreferrer">{e(editorial_title(r))}</a></article>'

def gazette_archive(records):
    if not records:
        return "<p>No hay publicaciones indexadas.</p>"
    months=defaultdict(list)
    for r in records:
        months[r["published_at"][:7]].append(r)
    names=("enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre")
    groups=[]
    links=[]
    for key,items in sorted(months.items(),reverse=True):
        year,month=key.split("-")
        label=f"{names[int(month)-1].capitalize()} {year}"
        links.append(f'<a href="#mes-{e(key)}">{e(label)} ({len(items)})</a>')
        groups.append(f'<section id="mes-{e(key)}" class="section"><h2>{e(label)} · {len(items)} actos</h2><div class="weekly-list">'+ "".join(map(bulletin_card,items))+"</div></section>")
    return f'<p><strong>{len(records)} actos indexados</strong> · {e(records[-1]["published_at"][:10])} a {e(records[0]["published_at"][:10])}</p><p>Archivo por mes: '+ " · ".join(links)+"</p>"+ "".join(groups)

def signal_card(r):
    from .static_pages import readable_date
    stamp=("Publicado: "+readable_date(r["published_date"])) if r.get("published_date") else ("Localizado: "+str(r.get("observed_on") or "sin fecha"))
    quote=("<blockquote>"+e(r["quote"])+"</blockquote>") if r.get("quote") else ("<p>"+e(r.get("summary"))+"</p>" if r.get("summary") else "")
    return f'<article class="weekly-card"><p class="weekly-meta">{e(r["sector"])} · {e(stamp)}</p><h3>{e(r["title"])}</h3><p><strong>{e(r["speaker"])}</strong> · {e(r["publisher"])}</p>{quote}<a href="{e(r["url"])}" target="_blank" rel="noopener noreferrer">Publicación original ↗</a></article>'

def page(title,description,body,route):
    image="radar.png"
    canonical="https://selguetagodoy.github.io/techscope-chile/"+route+"/"
    return f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)} | TechScope Chile</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{canonical}"><meta property="og:title" content="{e(title)} | TechScope Chile"><meta property="og:description" content="{e(description)}"><meta property="og:image" content="{canonical.rsplit(route+"/",1)[0]}assets/og/{image}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{canonical.rsplit(route+"/",1)[0]}assets/og/{image}"><link rel="stylesheet" href="../assets/styles.css?v=20261130-premium34"><link rel="stylesheet" href="../assets/fonts.css"><link rel="icon" type="image/svg+xml" href="../assets/brand.svg"></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header("../",route)}<main id="main" class="wrap section"><nav class="breadcrumb" aria-label="Ruta"><a href="../">Inicio</a> / {e(title)}</nav><h1>{e(title)}</h1><p>{e(description)}</p>{body}</main><footer class="page-footer identity-footer"><div><strong>TechScope Chile · Inteligencia regulatoria digital</strong><p>Información pública con trazabilidad documental. Sebastián Elgueta Godoy.</p></div><nav aria-label="Enlaces del proyecto"><a href="../fuentes/">Fuentes y metodología</a><a href="../reportes/">Reportes</a></nav></footer><script src="../assets/navigation.js?v=20261130-premium34" defer></script></body></html>'

def build_public_signals(records,status):
    official=bulletin_records(records)
    src=next((r for r in status.get("sources",[]) if r.get("id")=="diario-oficial"),{})
    info="Cobertura parcial del Diario Oficial: esta selección incluye los actos y normas identificados en el registro disponible y no constituye un índice exhaustivo. Consulta la edición oficial para revisar la publicación completa."
    source_links='<p><a href="https://www.diariooficial.interior.gob.cl/edicionelectronica/index.php">Edición oficial</a> · <a href="https://www.bcn.cl/leychile/">LeyChile</a> · <a href="https://www.senado.cl/actividad-legislativa/comisiones/citaciones">Citaciones del Senado</a> · <a href="https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx">Citaciones de la Cámara (acceso automatizado restringido)</a> · <a href="../calendario/">Calendario regulatorio</a></p>'
    atomic_text(SITE/"boletin-oficial"/"index.html",page("Boletín Oficial y novedades regulatorias","Publicaciones indexadas del Diario Oficial. Verifique vigencia, modificaciones y texto en el documento original.",f'<p>{e(info)}</p>{source_links}'+gazette_archive(official),"boletin-oficial"))
    doc=read_json(DATA/"curated/public_signals.json",{})
    # A post must have a confirmed publication date and a short literal quote
    # before it can be presented as a person's or institution's statement.
    signals=[r for r in doc.get("items",[]) if valid_url(r.get("url")) and r.get("published_date") and r.get("quote") and len(str(r.get("quote") or ""))<=280]
    accounts=[r for r in doc.get("accounts",[]) if valid_url(r.get("url")) and str(r.get("kind") or "").casefold()=="institucional"]
    directory="".join(f'<tr><td><a href="{e(a["url"])}" target="_blank" rel="noopener noreferrer">{e(a["name"])}</a></td><td>{e(a["kind"])}</td><td>{e(a["sector"])}</td><td>{e(a["access"])}</td></tr>' for a in accounts)
    note="Publicaciones con fecha confirmada y cita literal breve enlazada a su origen. Las voces institucionales y personales se muestran por separado. El directorio contiene cuentas institucionales; no es un feed completo."
    atomic_json(SITE/"data/public-signals.json",{"items":signals,"accounts":accounts,"method":note})
    institutional=[r for r in signals if str(r.get("kind") or "").casefold()=="institucional"]
    personal=[r for r in signals if r not in institutional]
    publications = '<h2>Publicaciones institucionales</h2><div class="weekly-list">'+("".join(map(signal_card,institutional)) or '<p class="empty-state">No hay publicaciones institucionales con fecha confirmada y cita literal en este corte.</p>')+'</div>'
    publications += '<h2>Voces personales</h2><div class="weekly-list">'+("".join(map(signal_card,personal)) or '<p class="empty-state">No hay citas personales con fecha confirmada y cita literal en este corte.</p>')+'</div>'
    atomic_text(SITE/"voces"/"index.html",page("Voces del ecosistema digital",note,publications+'<h2>Directorio institucional</h2><div class="table-scroll"><table class="data-table"><thead><tr><th>Cuenta pública</th><th>Tipo</th><th>Sector</th><th>Acceso</th></tr></thead><tbody>'+directory+'</tbody></table></div>',"voces"))
    # The homepage content is generated on every build, including static fallback.
    for filename in [SITE/"index.html",*(SITE/p/"index.html" for p in ("radar","datos","licitaciones","reportes","fuentes","buscar"))]:
        if not filename.exists():continue
        text=filename.read_text(encoding="utf-8")
        if 'id="home-official-bulletin"' not in text:
            section='<section id="home-official-bulletin" data-view="resumen" class="section"><div class="section-heading"><div><h2>Boletín Oficial y novedades regulatorias</h2><p>Actos publicados en la fuente oficial, separados de opiniones y noticias.</p></div><a href="boletin-oficial/">Ver boletín →</a></div><div id="home-do-cards" class="weekly-list"></div><!-- static:home-do-cards --></section><section id="home-public-voices" data-view="resumen" class="section"><div class="section-heading"><div><h2>Voces del ecosistema digital</h2><p>Declaraciones públicas y publicaciones de líderes e instituciones. Selección editorial, no normativa.</p></div><a href="voces/">Ver publicaciones y cuentas →</a></div><div id="home-voice-cards" class="weekly-list"></div><!-- static:home-voice-cards --></section>'
            if filename.parent!=SITE:section=section.replace('data-view="resumen"','data-view="resumen" hidden')
            text=text.replace('<section id="destacados"',section+'<section id="destacados"',1)
        text=replace_block(text,"home-do-cards","".join(map(bulletin_card,official[:5])) or "<p>No hay documentos indexados.</p>")
        text=replace_block(text,"home-voice-cards","".join(map(signal_card,signals[:4])))
        if not signals:
            text=re.sub(r'<section id="home-public-voices"[^>]*>.*?</section>', '', text, count=1, flags=re.S)
        atomic_text(filename,text)
