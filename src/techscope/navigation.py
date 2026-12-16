"""Normalize the public navigation and the hierarchy of the landing page."""
from pathlib import Path
import re
from html import escape
from .storage import SITE, atomic_text

GROUPS = (
    ("Normas y plazos", (("Boletín Oficial", "boletin-oficial/"), ("Leyes y decretos", "biblioteca/"), ("Dictámenes de Contraloría", "radar/?type=dictamen"), ("Reglamentos en Contraloría", "contraloria-reglamentos/"), ("Obligaciones", "obligaciones/"), ("Consultas públicas", "calendario/?reg-type=Consulta+p%C3%BAblica"), ("Calendario", "calendario/"), ("Registro OIV", "oiv/"))),
    ("Temas", (("Ciberseguridad", "ciberseguridad/"), ("IA y datos personales", "ia-datos/"), ("Economía digital", "economia-digital/"), ("Inteligencia empresarial", "inteligencia-empresarial/"), ("Homologaciones", "homologaciones/"))),
    ("Histórico y datos", (("Dashboard ejecutivo", "dashboard/"), ("Histórico consultable", "radar/"), ("Congreso", "radar/#agenda"), ("Estadísticas y Atlas", "datos/"), ("Comparador histórico", "comparador/"), ("Fichas territoriales", "territorio/"), ("Compras públicas", "licitaciones/"))),
    ("Reporte y fuentes", (("Voces del ecosistema", "voces/"), ("Reportes", "reportes/"), ("Prensa y mercado", "radar/?scope=media"), ("Fuentes y metodología", "fuentes/"), ("Diccionario de datos", "metodologia/"))),
)
DIRECT_LINKS = (("Telecomunicaciones", "telecomunicaciones/"), ("Data Centers", "data-centers/"))
BASE = "https://selguetagodoy.github.io/techscope-chile/"
TITLES = {path.rstrip("/"): label for _, links in GROUPS for label,path in links if "?" not in path}
TITLES.update({path.rstrip("/"): label for label,path in DIRECT_LINKS})
TITLES["buscar"] = "Buscar"
TITLES.update({"radar":"Radar regulatorio y novedades","datos":"Inclusión y desconexión digital en Chile","licitaciones":"Compras públicas y licitaciones","reportes":"Reportes de inteligencia regulatoria","fuentes":"Fuentes y cobertura","buscar":"Buscar en TechScope Chile"})
VIEW_ROUTES = {"radar", "datos", "licitaciones", "reportes", "fuentes", "buscar"}

def nav(prefix, route):
    def link(label, path):
        current = ' aria-current="page"' if route == path.rstrip("/") else ""
        return f'<a href="{path if path.startswith("https://") else prefix+path}"{current}>{escape(label)}</a>'
    def group(title, links):
        active = any(route == path.rstrip("/") for _,path in links)
        return f'<details class="nav-group{" nav-active" if active else ""}"><summary>{escape(title)}</summary><div class="nav-menu">' + "".join(link(label,path) for label,path in links) + "</div></details>"
    reg, obs, data, report = (links for _,links in GROUPS)
    parts = [link("Inicio", ""), link("Radar", "radar/"),
             group("Regulación", tuple(x for x in reg if x[1]!="calendario/")),
             group("Observatorios", obs+DIRECT_LINKS+(("Conectividad y 5G","conectividad/"),("Comparador de operadores móviles","operadores-moviles/"))),
             group("Datos", tuple(x for x in data if x[1]!="radar/")),
             link("Agenda", "calendario/"),
             group("Análisis", tuple(x for x in report if x[1] not in {"fuentes/","metodologia/"})),
             group("Recursos", tuple(x for x in report if x[1] in {"fuentes/","metodologia/"}))]

    return '<nav id="main-nav" class="main-nav wrap unified-nav" aria-label="Navegación principal">'+"".join(parts)+"</nav>"

def header(prefix, route):
    return ('<header class="site-header"><div class="header-row wrap">'
            f'<a class="brand" href="{prefix}"><span class="brand-mark" aria-hidden="true">T</span><span><strong>techscope.</strong><small>Inteligencia digital de Chile</small></span></a>'
            f'<button class="mobile-menu-toggle" id="main-menu-toggle" type="button" aria-expanded="false" aria-controls="main-nav"><span aria-hidden="true">☰</span><span>Menú</span></button>'
            f'<a class="quiet-button nav-search" href="{prefix}buscar/">Buscar</a>'
            f'<a class="source-link" href="{prefix}fuentes/"><span class="coverage-dot" aria-hidden="true"></span><span>Fuentes</span></a></div>{nav(prefix,route)}</header>')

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

def premium_home(text):
    """Keep the homepage to its editorial content; every interactive view has its own route."""
    tokens=list(re.finditer(r'</?section\b[^>]*>',text,re.I|re.S));stack=[];remove=[];brief_seen=False
    for token in tokens:
        tag=token.group(0)
        if tag.startswith('</'):
            if not stack:continue
            should_remove,start,is_root=stack.pop()
            if is_root and should_remove:remove.append((start,token.end()))
            continue
        root=not stack
        if root:
            keep='class="hero"' in tag
            if ('id="homepage-brief"' in tag or 'id="editorial-home"' in tag) and not brief_seen:keep=True;brief_seen=True
        else:keep=True
        should_remove=(stack[-1][0] if stack else not keep)
        stack.append((should_remove,token.start(),root))
    for start,end in reversed(remove):text=text[:start]+text[end:]
    text=re.sub(r'<dialog\b[^>]*id="doc-drawer"[^>]*>.*?</dialog>','',text,count=1,flags=re.S)
    text=re.sub(r'<details\b[^>]*id="optional-coverage"[^>]*>.*?</details>','',text,count=1,flags=re.S)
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

        text=re.sub(r'<link\b[^>]*href="https://fonts\.googleapis\.com/css2\?[^"]+"[^>]*>', '', text)
        text=re.sub(r'<link\b[^>]*rel="preconnect"[^>]*href="https://fonts\.(?:googleapis|gstatic)\.com"[^>]*>', '', text)
        if f'{prefix}assets/fonts.css' not in text:
            text=text.replace("</head>",f'<link rel="stylesheet" href="{prefix}assets/fonts.css"></head>',1)
        if '<option value="dictamen">' not in text:
            text=text.replace('<option value="norma">Norma</option>','<option value="norma">Norma</option><option value="dictamen">Dictamen de Contraloría</option>')
        text=text.replace("Bolet?n Oficial","Boletín Oficial").replace("Ver bolet?n ?","Ver boletín →")
        if re.search(r'<header class="site-header">',text) and 'id="search"' in text:
            text=re.sub(r'<nav class="main-nav[^"]*"[^>]*>.*?</nav>',lambda _:nav(prefix,route),text,count=1,flags=re.S)
        elif re.search(r'<header\b.*?</header>',text,re.S):
            text=re.sub(r'<header\b.*?</header>',lambda _:header(prefix,route),text,count=1,flags=re.S)
        else:
            text=text.replace("<body>","<body>"+header(prefix,route),1)
        if 'id="main-menu-toggle"' not in text:
            text=text.replace('<label class="search-box">','<button class="mobile-menu-toggle" id="main-menu-toggle" type="button" aria-expanded="false" aria-controls="main-nav"><span aria-hidden="true">☰</span><span>Menú</span></button><label class="search-box">',1)
        text=re.sub(r'<a class="source-link" id="header-update"[^>]*>.*?</a>',f'<a class="source-link" id="header-update" href="{prefix}fuentes/" aria-label="Estado de cobertura: consultar fuentes y metodología"><span class="coverage-dot" aria-hidden="true"></span><span>Fuentes</span></a>',text,count=1,flags=re.S)
        if route != "acerca":
            text=re.sub(r'<a href="mailto:[^"]*subject=Solicitud[^"]*">Solicitar demo</a>', '', text, flags=re.I)
        text=re.sub(r'<span class="brand-mark" aria-hidden="true">.*?</span>',lambda _:f'<span class="brand-mark" aria-hidden="true"><img src="{prefix}assets/brand.svg" alt="" width="44" height="44"></span>',text,count=1,flags=re.S)
        if 'rel="icon"' not in text:
            text=text.replace("</head>",f'<link rel="icon" type="image/svg+xml" href="{prefix}assets/brand.svg"></head>',1)
        text=re.sub(r'(assets/styles\.css)(?:\?[^\"]*)?', r'\1?v=20261130-agenda8',text)
        text=re.sub(r'(assets/regulatory\.js)(?:\?[^\"]*)?', r'\1?v=20261130-agenda8',text)
        if 'assets/navigation.js' in text:
            text=re.sub(r'(assets/navigation\.js)(?:\?[^\"]*)?', r'\1?v=20261130-agenda8',text)
        else:
            text=text.replace("</body>",f'<script src="{prefix}assets/navigation.js?v=20261130-agenda8" defer></script></body>',1)
        if route=="":
            text=re.sub(r'<script\b[^>]*src="(?:\./)?assets/(?:app\.js|digital-inclusion\.js)(?:\?[^"]*)?"[^>]*>\s*</script>', '', text)
        footer=(f'<footer class="page-footer identity-footer" aria-label="Acerca de TechScope"><div><strong>TechScope Chile · Inteligencia regulatoria digital</strong><p>Proyecto creado y desarrollado por <a class="creator-credit" href="{prefix}acerca/">Sebastián Elgueta Godoy</a>, sociólogo e investigador en políticas públicas, regulación y transformación digital. · 2026 · Proyecto independiente.</p><p class="creator-contact"><a href="mailto:e.elguetagodoy@gmail.com">Contacto</a> · <a href="https://github.com/selguetagodoy">GitHub</a> · <a href="https://cl.linkedin.com/in/sebastian-elgueta-godoy">LinkedIn</a></p><p>Zona horaria: America/Santiago · La información no sustituye la consulta a la fuente oficial.</p></div><nav aria-label="Enlaces del proyecto"><a href="{prefix}acerca/">Sobre el creador</a><a href="{prefix}fuentes/">Fuentes y metodología</a><a href="{prefix}reportes/">Reportes</a><a href="{prefix}biblioteca/">Biblioteca normativa</a></nav></footer>')
        if re.search(r'<footer class="page-footer[^"]*"',text):
            text=re.sub(r'<footer class="page-footer[^"]*"[^>]*>.*?</footer>',lambda _:footer,text,count=1,flags=re.S)
        else:
            text=text.replace("</main>",footer+"</main>",1)
        if not route or route in VIEW_ROUTES:
            tiles=(("Ciberseguridad","Normativa, obligaciones y operadores de importancia vital","ciberseguridad/"),("IA y datos personales","Regulación, privacidad y proyectos legislativos","ia-datos/"),("Economía digital","Plataformas, competencia y servicios","economia-digital/"),("Telecomunicaciones","Espectro, conectividad y regulación sectorial","telecomunicaciones/"),("Data Centers","Proyectos, energía y permisos ambientales","data-centers/"),("Inteligencia empresarial","Inversiones y movimientos corporativos","inteligencia-empresarial/"),("Homologaciones","Normas técnicas y certificaciones","homologaciones/"))
            tile_html="".join(f'<a href="{path}"><strong>{escape(title)}</strong><span>{escape(desc)}</span></a>' for title,desc,path in tiles)
            text=re.sub(r'(<section data-view="resumen" class="section sector-entry">.*?<div class="sector-tiles">).*?(</div>)',lambda m:m[1]+tile_html+m[2],text,count=1,flags=re.S)
            text=re.sub(r'(<div class="regulatory-shortcuts home-shortcuts">).*?(</div>)',lambda m:m[1]+''.join(f'<a href="{path}">{label}</a>' for label,path in GROUPS[0][1])+m[2],text,count=1,flags=re.S)
        text=re.sub(r'(assets/app\.js)(?:\?[^\"]*)?',r'\1?v=20261130-audit10',text)
        text=re.sub(r'(assets/sector\.js)(?:\?[^\"]*)?',r'\1?v=master11',text)
        text=re.sub(r'(assets/regulatory\.js)(?:\?[^\"]*)?',r'\1?v=20261130-agenda8',text)
        if not route:
            text=home_order(text)
        if route in VIEW_ROUTES:
            title=f"{TITLES[route]} | TechScope Chile"
            text=re.sub(r'<title>.*?</title>',f'<title>{escape(title)}</title>',text,count=1,flags=re.S)
            text=re.sub(r'<meta property="og:title" content="[^"]*">',f'<meta property="og:title" content="{escape(title)}">',text,count=1)
        section_image = "home" if not route else "data" if route=="datos" else "radar" if route in {"radar","buscar","licitaciones"} else "sources" if route in {"fuentes","reportes"} else "sector"
        image_url = BASE+"assets/og/"+section_image+".png"
        if 'property="og:image"' not in text:
            text=text.replace("</head>",f'<meta property="og:image" content="{image_url}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{image_url}"></head>',1)
        else:
            text=re.sub(r'<meta property="og:image" content="[^"]*">',f'<meta property="og:image" content="{image_url}">',text,count=1)
        if not re.search(r'<link rel="canonical"',text):
            text=text.replace("</head>",f'<link rel="canonical" href="{BASE}{route+"/" if route else ""}"></head>',1)
        elif route in VIEW_ROUTES:
            text=re.sub(r'<link rel="canonical" href="[^"]*">',f'<link rel="canonical" href="{BASE}{route}/">',text,count=1)
        text=re.sub(r'(href="(?:\.\./)*assets/styles\.css)(?:\?[^"]*)?"',r'\1?v=20261130-agenda8"',text)
        if not route:
            text=premium_home(text)
        text=re.sub(r'[ \t]+(?=\n)','',text)
        if text!=old: atomic_text(page,text)

if __name__ == "__main__":
    normalize()
