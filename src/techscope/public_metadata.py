"""Public sharing assets, canonical sitemap and metadata for generated pages."""
from datetime import datetime
from zoneinfo import ZoneInfo
from html import escape, unescape
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from .storage import atomic_text, read_json
from .static_pages import BASE, slug

def sharing_assets(site):
    from PIL import Image, ImageDraw, ImageFont
    assets = site / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    navy = "#10263d"
    teal = "#71d7c4"
    def font(size, bold=False):
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        try: return ImageFont.truetype(name, size)
        except OSError: return ImageFont.load_default(size=size)
    image = Image.new("RGB", (1200,630), navy)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((74,74,164,164),radius=16,fill=teal)
    draw.text((119,119),"T",font=font(55,True),fill=navy,anchor="mm")
    draw.text((192,85),"TECHSCOPE CHILE",font=font(32,True),fill=teal)
    draw.line((75,203,1125,203),fill="#38536d",width=2)
    draw.text((75,246),"Inteligencia regulatoria",font=font(66,True),fill="white")
    draw.text((75,327),"y economía digital",font=font(66,True),fill="white")
    draw.text((75,475),"Normas  /  Datos  /  Agenda legislativa  /  Chile",font=font(27),fill="#b7c9db")
    image.save(assets/"og-share.png",optimize=True)
    icon = Image.new("RGB",(64,64),navy)
    d = ImageDraw.Draw(icon)
    d.text((32,32),"T",font=font(43,True),fill=teal,anchor="mm")
    icon.save(site/"favicon.ico",sizes=[(16,16),(32,32),(64,64)])

def finalize_metadata(site, records):
    sharing_assets(site)
    record_dates = {f"registro/{slug(r)}/":str(r.get("last_change_at") or r.get("first_seen_at") or "")[:10] for r in records}
    reports = read_json(site/"reportes/index.json",[]) or []
    report_dates = {r["html_url"]:str(r.get("generated_at") or "")[:10] for r in reports if r.get("html_url") and int(r.get("item_count") or 0)>0}
    paths = sorted(site.rglob("index.html")) + [site/p for p in report_dates if (site/p).is_file()]
    today=datetime.now(ZoneInfo("America/Santiago")).date().isoformat()
    descriptions={
        "": "Inteligencia regulatoria digital de Chile: qué cambió hoy, documentos oficiales y plazos próximos.",
        "radar/": "Explora normas, dictámenes, proyectos y noticias regulatorias de Chile por fecha, organismo y tipo.",
        "datos/": "Estadísticas y mapas de conectividad, inclusión digital y territorio en Chile, con fuente y período.",
        "fuentes/": "Consulta las fuentes públicas, el estado de cobertura y la metodología del observatorio.",
        "reportes/": "Cortes diarios con novedades verificadas de regulación y economía digital en Chile.",
        "boletin-oficial/": "Selección parcial de actos del Diario Oficial con fecha, organismo y enlace al texto original.",
        "voces/": "Publicaciones y declaraciones del ecosistema digital, separadas de los actos oficiales.",
        "homologaciones/": "Normas técnicas, certificaciones y homologaciones de equipos y servicios en Chile.",
        "territorio/": "Indicadores regionales y comunales de conectividad digital en Chile, con período y fuente.",
        "calendario/": "Consultas abiertas, plazos futuros y fechas de vigencia documentadas en fuentes oficiales.",
        "historial-plazos/": "Plazos y consultas ya cerrados, conservados como historial documental.",
        "acerca/": "Propósito, método y creador del observatorio TechScope Chile."
    }
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("",ns)
    root = ET.Element(f"{{{ns}}}urlset")
    for page in paths:
        if not page.is_file(): continue
        rel = page.relative_to(site).as_posix()
        route = rel[:-len("index.html")] if rel.endswith("index.html") else rel
        canon = BASE + route
        node = ET.SubElement(root,f"{{{ns}}}url")
        ET.SubElement(node,f"{{{ns}}}loc").text=canon
        stamp=record_dates.get(route) or report_dates.get(route) or today
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",stamp):
            ET.SubElement(node,f"{{{ns}}}lastmod").text=stamp
        html=page.read_text(encoding="utf-8")
        if "</head>" not in html: continue
        old=html
        title=re.search(r"<title>(.*?)</title>",html,re.S)
        label=unescape(title.group(1)) if title else "TechScope Chile"
        existing_description=re.search(r'<meta name="description" content="([^"]*)"',html)
        description=descriptions.get(route,unescape(existing_description.group(1)) if existing_description else f"{label.split('|')[0].strip()} · Información pública, regulación y economía digital de Chile.")
        tags=[]
        description_tag=f'<meta name="description" content="{escape(description,quote=True)}">'
        if re.search(r'<meta name="description"[^>]*>',html):
            html=re.sub(r'<meta name="description"[^>]*>',lambda _:description_tag,html,count=1)
        else: tags.append(description_tag)
        share_image=f'{BASE}assets/og-share.png'
        if re.search(r'<meta property="og:image"[^>]*>',html):
            html=re.sub(r'<meta property="og:image"[^>]*>',lambda _:f'<meta property="og:image" content="{share_image}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">',html,count=1)
        else:
            tags.append(f'<meta property="og:image" content="{share_image}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">')
        if re.search(r'<meta name="twitter:image"[^>]*>',html):
            html=re.sub(r'<meta name="twitter:image"[^>]*>',lambda _:f'<meta name="twitter:image" content="{share_image}">',html,count=1)
        else:
            tags.append(f'<meta name="twitter:image" content="{share_image}">')
        og_title=f'<meta property="og:title" content="{escape(label,quote=True)}">'
        og_description=f'<meta property="og:description" content="{escape(description,quote=True)}">'
        if re.search(r'<meta property="og:title"[^>]*>',html):html=re.sub(r'<meta property="og:title"[^>]*>',lambda _:og_title,html,count=1)
        else:tags.append(og_title)
        if re.search(r'<meta property="og:description"[^>]*>',html):html=re.sub(r'<meta property="og:description"[^>]*>',lambda _:og_description,html,count=1)
        else:tags.append(og_description)
        if not re.search(r'<meta name="twitter:card"',html):tags.append('<meta name="twitter:card" content="summary_large_image">')
        if not re.search(r'<meta property="og:url"',html): tags.append(f'<meta property="og:url" content="{canon}">')
        if not re.search(r'<link rel="canonical"',html): tags.append(f'<link rel="canonical" href="{canon}">')
        if re.search(r'<link rel="icon"[^>]*href="[^"]*favicon\.ico"',html):
            html=re.sub(r'<link rel="icon"[^>]*href="[^"]*favicon\.ico"[^>]*>',lambda _:f'<link rel="icon" href="{BASE}favicon.ico">',html,count=1)
        else:
            tags.append(f'<link rel="shortcut icon" href="{BASE}favicon.ico">')
        if tags: html=html.replace("</head>","".join(tags)+"</head>",1)
        if html!=old: atomic_text(page,html)
    atomic_text(site/"sitemap.xml",ET.tostring(root,encoding="unicode",xml_declaration=True))
