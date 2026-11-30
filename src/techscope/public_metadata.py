"""Public sharing assets, canonical sitemap and metadata for generated pages."""
from datetime import datetime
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
    report_dates = {r["html_url"]:str(r.get("generated_at") or "")[:10] for r in reports if r.get("html_url")}
    paths = sorted(site.rglob("index.html")) + [site/p for p in report_dates]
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
        stamp=record_dates.get(route) or report_dates.get(route)
        if stamp and re.fullmatch(r"\d{4}-\d{2}-\d{2}",stamp):
            ET.SubElement(node,f"{{{ns}}}lastmod").text=stamp
        html=page.read_text(encoding="utf-8")
        if "</head>" not in html: continue
        old=html
        title=re.search(r"<title>(.*?)</title>",html,re.S)
        label=unescape(title.group(1)) if title else "TechScope Chile"
        description=f"{label.split('|')[0].strip()} · Información pública, regulación y economía digital de Chile."
        tags=[]
        if not re.search(r'<meta name="description"',html): tags.append(f'<meta name="description" content="{escape(description,quote=True)}">')
        if not re.search(r'<meta property="og:image"',html): tags.append(f'<meta property="og:image" content="{BASE}assets/og-share.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">')
        if not re.search(r'<meta property="og:title"',html): tags.append(f'<meta property="og:title" content="{escape(label,quote=True)}">')
        if not re.search(r'<meta property="og:url"',html): tags.append(f'<meta property="og:url" content="{canon}">')
        if not re.search(r'<link rel="canonical"',html): tags.append(f'<link rel="canonical" href="{canon}">')
        if not re.search(r'<link rel="icon"',html): tags.append(f'<link rel="icon" href="{BASE}favicon.ico">')
        if tags: html=html.replace("</head>","".join(tags)+"</head>",1)
        if html!=old: atomic_text(page,html)
    atomic_text(site/"sitemap.xml",ET.tostring(root,encoding="unicode",xml_declaration=True))
