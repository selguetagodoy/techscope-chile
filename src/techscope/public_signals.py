"""Separate official documentary coverage from curated public statements."""
from .storage import SITE, DATA, read_json, atomic_json, atomic_text
from .static_pages import e, replace_block
from urllib.parse import urlsplit

def valid_url(url):
    p=urlsplit(str(url or ""))
    return p.scheme=="https" and bool(p.hostname)

def bulletin_records(records):
    return sorted([r for r in records if r.get("source_id")=="diario-oficial" and r.get("published_at") and valid_url(r.get("url"))], key=lambda r:r["published_at"],reverse=True)

def bulletin_card(r):
    return f'<article class="weekly-card"><p class="weekly-meta">{e(str(r["published_at"])[:10])} · {e(r.get("cve") or "Diario Oficial")}</p><a href="{e(r["url"])}" target="_blank" rel="noopener noreferrer">{e(r["title"])}</a></article>'

def signal_card(r):
    stamp="Publicado: "+r["published_date"] if r.get("published_date") else "Localizado: "+r["observed_on"]
    return f'<article class="weekly-card"><p class="weekly-meta">{e(r["kind"])} · {e(r["sector"])} · {e(stamp)}</p><h3>{e(r["title"])}</h3><p><strong>{e(r["speaker"])}</strong> · {e(r["publisher"])}</p><p>{e(r["summary"])}</p><a href="{e(r["url"])}" target="_blank" rel="noopener noreferrer">Publicación original en LinkedIn ↗</a></article>'

def page(title,description,body):
    return f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)} | TechScope Chile</title><link rel="stylesheet" href="../assets/styles.css"></head><body><header><a href="../">TechScope Chile</a></header><main class="wrap section"><h1>{e(title)}</h1><p>{e(description)}</p>{body}</main></body></html>'

def build_public_signals(records,status):
    official=bulletin_records(records)
    src=next((r for r in status.get("sources",[]) if r.get("id")=="diario-oficial"),{})
    info=f'Última consulta exitosa: {str(src.get("last_success_at") or "sin confirmación")} · {len(official)} documentos indexados. Cobertura selectiva, no exhaustiva.'
    source_links='<p><a href="https://www.diariooficial.interior.gob.cl/edicionelectronica/index.php">Edición oficial</a> · <a href="https://www.bcn.cl/leychile/">LeyChile</a> · <a href="https://www.senado.cl/actividad-legislativa/comisiones/citaciones">Citaciones del Senado</a> · <a href="https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx">Citaciones de la Cámara (acceso automatizado restringido)</a> · <a href="../calendario/">Calendario regulatorio</a></p>'
    atomic_text(SITE/"boletin-oficial"/"index.html",page("Boletín Oficial y novedades regulatorias","Publicaciones indexadas del Diario Oficial. Verifique vigencia, modificaciones y texto en el documento original.",f'<p>{e(info)}</p>{source_links}<div class="weekly-list">'+("".join(map(bulletin_card,official)) or "<p>No hay publicaciones indexadas.</p>")+"</div>"))
    doc=read_json(DATA/"curated/public_signals.json",{})
    signals=[r for r in doc.get("items",[]) if valid_url(r.get("url"))]
    accounts=[r for r in doc.get("accounts",[]) if valid_url(r.get("url"))]
    directory="".join(f'<tr><td><a href="{e(a["url"])}" target="_blank" rel="noopener noreferrer">{e(a["name"])}</a></td><td>{e(a["kind"])}</td><td>{e(a["sector"])}</td><td>{e(a["access"])}</td></tr>' for a in accounts)
    note="Selección editorial de publicaciones públicas localizadas en la web. No es un feed completo ni una captura automática de LinkedIn. Cuando la fecha original no está confirmada, se indica la fecha de localización. Las opiniones no son actos normativos."
    atomic_json(SITE/"data/public-signals.json",{"items":signals,"accounts":accounts,"method":note})
    atomic_text(SITE/"voces"/"index.html",page("Voces del ecosistema digital",note,'<h2>Declaraciones y publicaciones</h2><div class="weekly-list">'+ "".join(map(signal_card,signals))+'</div><h2>Directorio de seguimiento</h2><div class="table-scroll"><table class="data-table"><thead><tr><th>Cuenta pública</th><th>Tipo</th><th>Sector</th><th>Acceso</th></tr></thead><tbody>'+directory+'</tbody></table></div>'))
    # The homepage content is generated on every build, including static fallback.
    for filename in [SITE/"index.html",*(SITE/p/"index.html" for p in ("radar","datos","licitaciones","reportes","fuentes","buscar"))]:
        if not filename.exists():continue
        text=filename.read_text(encoding="utf-8")
        if 'id="home-official-bulletin"' not in text:
            section='<section id="home-official-bulletin" data-view="resumen" class="section"><div class="section-heading"><div><h2>Boletín Oficial y novedades regulatorias</h2><p>Cobertura parcial del Diario Oficial: consulta la selección indexada y la edición oficial.</p></div><a href="boletin-oficial/">Ver boletín →</a></div><div id="home-do-cards" class="weekly-list"></div><!-- static:home-do-cards --></section><section id="home-public-voices" data-view="resumen" class="section"><div class="section-heading"><div><h2>Voces del ecosistema digital</h2><p>Publicaciones de líderes e instituciones; si no se confirma la fecha original, se muestra la de localización. Selección editorial, no normativa.</p></div><a href="voces/">Ver publicaciones y cuentas →</a></div><div id="home-voice-cards" class="weekly-list"></div><!-- static:home-voice-cards --></section>'
            if filename.parent!=SITE:section=section.replace('data-view="resumen"','data-view="resumen" hidden')
            text=text.replace('<section id="destacados"',section+'<section id="destacados"',1)
        text=text.replace("Actos publicados en la fuente oficial, separados de opiniones y noticias.","Cobertura parcial del Diario Oficial: consulta la selección indexada y la edición oficial.")
        text=replace_block(text,"home-do-cards","".join(map(bulletin_card,official[:5])) or "<p>No hay documentos indexados.</p>")
        text=replace_block(text,"home-voice-cards","".join(map(signal_card,signals[:4])))
        atomic_text(filename,text)
