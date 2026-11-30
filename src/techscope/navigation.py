"""Normalize the public navigation and the hierarchy of the landing page."""
from pathlib import Path
import re
from html import escape
from .storage import SITE, atomic_text

GROUPS = (
    ("Normas y plazos", (("Boletín Oficial", "boletin-oficial/"), ("Leyes y decretos", "biblioteca/"), ("Dictámenes de Contraloría", "radar/?type=dictamen"), ("Obligaciones", "obligaciones/"), ("Consultas públicas", "calendario/?reg-type=Consulta+p%C3%BAblica"), ("Calendario", "calendario/"), ("Registro OIV", "oiv/"))),
    ("Temas", (("Ciberseguridad", "ciberseguridad/"), ("IA y datos personales", "ia-datos/"), ("Economía digital", "economia-digital/"), ("Homologaciones", "homologaciones/"))),
    ("Histórico y datos", (("Histórico consultable", "radar/"), ("Congreso", "radar/#agenda"), ("Estadísticas y Atlas", "datos/"), ("Comparador histórico", "comparador/"), ("Fichas territoriales", "territorio/"), ("Compras públicas", "licitaciones/"))),
    ("Reporte y fuentes", (("Voces del ecosistema", "voces/"), ("Reportes", "reportes/"), ("Prensa y mercado", "radar/?scope=media"), ("Fuentes y metodología", "fuentes/"), ("Diccionario de datos", "metodologia/"))),
)
DIRECT_LINKS = (("Telecomunicaciones", "telecomunicaciones/"), ("Data Centers", "data-centers/"))
BASE = "https://selguetagodoy.github.io/techscope-chile/"
TITLES = {path.rstrip("/"): label for _, links in GROUPS for label,path in links if "?" not in path}
TITLES.update({path.rstrip("/"): label for label,path in DIRECT_LINKS})
TITLES["buscar"] = "Buscar"
VIEW_ROUTES = {"radar", "datos", "licitaciones", "reportes", "fuentes", "buscar"}

def nav(prefix, route):
    def link(label, path):
        current = ' aria-current="page"' if route == path.rstrip("/") else ""
        return f'<a href="{path if path.startswith("https://") else prefix+path}"{current}>{escape(label)}</a>'
    parts = [link("Hoy y semana", "")]
    for title, links in GROUPS:
        active = any(route == p.rstrip("/") for _,p in links)
        parts.append(f'<details class="nav-group{" nav-active" if active else ""}"><summary>{escape(title)}</summary><div class="nav-menu">' + "".join(link(label,path) for label,path in links) + "</div></details>")
        if title == "Temas":
            parts.extend(link(label,path) for label,path in DIRECT_LINKS)
    return '<nav class="main-nav wrap unified-nav" aria-label="Navegación principal">'+"".join(parts)+"</nav>"

def header(prefix, route):
    return ('<header class="site-header"><div class="header-row wrap">'
            f'<a class="brand" href="{prefix}"><span class="brand-mark" aria-hidden="true">T</span><span><strong>TECHSCOPE CHILE</strong><small>INTELIGENCIA REGULATORIA DIGITAL</small></span></a>'
            f'<a class="quiet-button nav-search" href="{prefix}buscar/">Buscar en TechScope</a>'
            f'<a class="source-link" href="{prefix}fuentes/">Fuentes y actualización</a></div>{nav(prefix,route)}</header>')

def home_order(text):
    # Preserve the IDs used by the data renderers. Only reorder the sections.
    sections = list(re.finditer(r'<section\b[^>]*data-view="resumen"[^>]*>.*?</section>',text,re.S))
    if len(sections) < 5:
        return text
    def rank(m):
        s=m[0]
        if 'class="hero"' in s: return 0
        if 'id="home-official-bulletin"' in s: return 4
        if 'id="home-public-voices"' in s: return 3
        if 'id="destacados"' in s: return 1
        if 'sector-entry' in s: return 2
        if 'id="radar-preview"' in s: return 3
        if 'id="pulso-sectorial"' in s: return 4
        return 5
    replacements = sorted(sections,key=rank)
    for old,new in reversed(list(zip(sections,replacements))):
        text=text[:old.start()]+new[0]+text[old.end():]
    return text

def normalize(site=SITE):
    pages = [site/"index.html", *sorted(site.glob("*/index.html"))]
    for page in pages:
        if not page.exists(): continue
        route = "" if page.parent==site else page.parent.name
        text=page.read_text(encoding="utf-8")
        prefix="./" if not route or '<base href="../"' in text else "../"
        old=text
        if not route or route in VIEW_ROUTES:
            # Chart.js and Leaflet are requested by app.js only on the data view.
            text=re.sub(r'<script\b[^>]*src="https://(?:cdn\.jsdelivr\.net/npm/chart\.js|unpkg\.com/leaflet@)[^"]*"[^>]*>\s*</script>', '', text)
            text=re.sub(r'<link\b[^>]*href="https://unpkg\.com/leaflet@[^"]+\.css"[^>]*>', '', text)

        text=re.sub(r'<link rel="stylesheet" href="https://fonts.googleapis.com/css2\?[^"]+">','',text)
        text=text.replace("</head>",'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&amp;family=Inter:wght@400;500;600;700&amp;family=Plus+Jakarta+Sans:wght@500;600;700;800&amp;display=swap"></head>',1)
        if '<option value="dictamen">' not in text:
            text=text.replace('<option value="norma">Norma</option>','<option value="norma">Norma</option><option value="dictamen">Dictamen de Contraloría</option>')
        text=text.replace("Bolet?n Oficial","Boletín Oficial").replace("Ver bolet?n ?","Ver boletín →")
        if re.search(r'<header class="site-header">',text) and 'id="search"' in text:
            text=re.sub(r'<nav class="main-nav[^"]*"[^>]*>.*?</nav>',lambda _:nav(prefix,route),text,count=1,flags=re.S)
        elif re.search(r'<header\b.*?</header>',text,re.S):
            text=re.sub(r'<header\b.*?</header>',lambda _:header(prefix,route),text,count=1,flags=re.S)
        else:
            text=text.replace("<body>","<body>"+header(prefix,route),1)
        text=re.sub(r'<span class="brand-mark" aria-hidden="true">.*?</span>',lambda _:f'<span class="brand-mark" aria-hidden="true"><img src="{prefix}assets/brand.svg" alt="" width="44" height="44"></span>',text,count=1,flags=re.S)
        if 'rel="icon"' not in text:
            text=text.replace("</head>",f'<link rel="icon" type="image/svg+xml" href="{prefix}assets/brand.svg"></head>',1)
        if 'assets/navigation.js' in text:
            text=re.sub(r'(assets/navigation\.js)(?:\?[^\"]*)?', r'\1?v=20261130-ux-review2',text)
        else:
            text=text.replace("</body>",f'<script src="{prefix}assets/navigation.js?v=20261130-ux-review2" defer></script></body>',1)
        footer=(f'<footer class="page-footer identity-footer" aria-label="Acerca de TechScope"><div><strong>TechScope Chile · Inteligencia regulatoria digital</strong><p>Proyecto independiente creado por Sebastián Elgueta Godoy. Información pública con trazabilidad documental.</p><p>Zona horaria: America/Santiago · La información no sustituye la consulta a la fuente oficial.</p></div><nav aria-label="Enlaces del proyecto"><a href="https://cl.linkedin.com/in/sebastian-elgueta-godoy" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a><a href="mailto:e.elguetagodoy@gmail.com">e.elguetagodoy@gmail.com</a><a href="mailto:e.elguetagodoy@gmail.com?subject=Solicitud%20de%20demo%20TechScope%20Chile">Solicitar demo</a><a href="mailto:e.elguetagodoy@gmail.com?subject=Aviso%20de%20norma%20o%20noticia%20TechScope%20Chile">Sugerir una norma o noticia</a><a href="https://selguetagodoy.github.io/bio-en.html" target="_blank" rel="noopener noreferrer">Perfil del creador ↗</a><a href="{prefix}fuentes/">Fuentes y metodología</a><a href="https://github.com/selguetagodoy/techscope-chile">Repositorio</a><a href="{prefix}reportes/">Reportes</a></nav></footer>')
        if re.search(r'<footer class="page-footer[^"]*"',text):
            text=re.sub(r'<footer class="page-footer[^"]*"[^>]*>.*?</footer>',lambda _:footer,text,count=1,flags=re.S)
        else:
            text=text.replace("</main>",footer+"</main>",1)
        if not route or route in VIEW_ROUTES:
            tiles=(("Ciberseguridad","Normativa, obligaciones y operadores de importancia vital","ciberseguridad/"),("IA y datos personales","Regulación, privacidad y proyectos legislativos","ia-datos/"),("Economía digital","Plataformas, competencia y servicios","economia-digital/"),("Telecomunicaciones","Espectro, conectividad y regulación sectorial","telecomunicaciones/"),("Data Centers","Proyectos, energía y permisos ambientales","data-centers/"),("Homologaciones","Normas técnicas y certificaciones","homologaciones/"))
            tile_html="".join(f'<a href="{path}"><strong>{escape(title)}</strong><span>{escape(desc)}</span></a>' for title,desc,path in tiles)
            text=re.sub(r'(<section data-view="resumen" class="section sector-entry">.*?<div class="sector-tiles">).*?(</div>)',lambda m:m[1]+tile_html+m[2],text,count=1,flags=re.S)
            text=re.sub(r'(<div class="regulatory-shortcuts home-shortcuts">).*?(</div>)',lambda m:m[1]+''.join(f'<a href="{path}">{label}</a>' for label,path in GROUPS[0][1])+m[2],text,count=1,flags=re.S)
        text=re.sub(r'(assets/app\.js)(?:\?[^\"]*)?',r'\1?v=20261130-ux-review2',text)
        text=re.sub(r'(assets/sector\.js)(?:\?[^\"]*)?',r'\1?v=master11',text)
        text=re.sub(r'(assets/regulatory\.js)(?:\?[^\"]*)?',r'\1?v=master11',text)
        if not route:
            text=home_order(text)
        if route in VIEW_ROUTES:
            title=f"{TITLES[route]} | TechScope Chile"
            text=re.sub(r'<title>.*?</title>',f'<title>{escape(title)}</title>',text,count=1,flags=re.S)
            text=re.sub(r'<meta property="og:title" content="[^"]*">',f'<meta property="og:title" content="{escape(title)}">',text,count=1)
        text=text.replace("TRES OBSERVATORIOS", "ÁREAS DE SEGUIMIENTO").replace("Explorar biblioteca normativa →","Biblioteca normativa →")
        if route in {"radar","datos","fuentes","reportes","boletin-oficial","voces","homologaciones","territorio"}:
            descriptions={"radar":"Radar de documentos, decisiones y actividad legislativa del ecosistema digital chileno.","datos":"Estadísticas de inclusión, conectividad y economía digital de Chile, con datos regionales y comunales.","fuentes":"Catálogo de organismos y fuentes públicas, cobertura y metodología de TechScope Chile.","reportes":"Archivo de cortes diarios y reportes semanales de regulación digital chilena.","boletin-oficial":"Selección de actos oficiales indexados sobre regulación digital chilena y enlaces a su texto original.","voces":"Publicaciones y declaraciones del ecosistema digital, separadas de los actos oficiales.","homologaciones":"Normas técnicas, certificaciones y homologaciones en Chile.","territorio":"Fichas regionales y comunales de conectividad e inclusión digital de Chile."}
            meta=f'<meta name="description" content="{escape(descriptions[route])}">'
            if re.search(r'<meta name="description"[^>]*>',text): text=re.sub(r'<meta name="description"[^>]*>',lambda _:meta,text,count=1)
            else: text=text.replace("</head>",meta+"</head>",1)
        if route == "datos":
            text=re.sub(r'<title>.*?</title>','<title>Inclusión y desconexión digital | TechScope Chile</title>',text,count=1,flags=re.S)
        if not re.search(r'<link rel="canonical"',text):
            text=text.replace("</head>",f'<link rel="canonical" href="{BASE}{route+"/" if route else ""}"></head>',1)
        elif route in VIEW_ROUTES:
            text=re.sub(r'<link rel="canonical" href="[^"]*">',f'<link rel="canonical" href="{BASE}{route}/">',text,count=1)
        text=re.sub(r'(href="(?:\.\./)*assets/styles\.css)(?:\?[^"]*)?"',r'\1?v=20261130-ux-review2"',text)
        if text!=old: atomic_text(page,text)

if __name__ == "__main__":
    normalize()
