"""Official CGR regulation tracking; not a register of laws in force."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from urllib.parse import urljoin
from html import escape
import requests
from lxml import html
from .storage import DATA,SITE,read_json,atomic_json,atomic_text
from .editorial import normalized
BASE="https://www.contraloria.cl/web/cgr/"
PATHS=("tramitacion-de-reglamentos","tramitacion-de-reglamentos-2026","tramitacion-de-reglamentos-retirados-2026")
TERMS=("digital","medios electronicos","firma electronica","datos personales","ciberseguridad","espectro radio","inteligencia artificial","autorizaciones sectoriales","interoperabilidad","centro de datos","centros de datos","aplicaciones de transporte","portabilidad de numeros","servicio de acceso a internet")
def clean(node):return " ".join(node.text_content().split())
def date_iso(s):
    try:return datetime.strptime(s,"%d/%m/%Y").date().isoformat()
    except ValueError:return None
def parse(content,url):
    tree=html.fromstring(content);tables=tree.xpath("//table")
    if not tables:raise ValueError("No regulation table")
    result=[]
    for row in tables[0].xpath("./tbody/tr|./tr"):
        cells=row.xpath("./td")
        if len(cells)!=8:continue
        number,year,ministry,undersecretary,title,entry=map(clean,cells[1:7])
        if not year.isdigit() or not date_iso(entry):continue
        state=" ".join(" ".join(cells[7].xpath("./text()")).split())
        history=[]
        for tr in cells[7].xpath(".//table//tr[td]"):
            td=tr.xpath("./td")
            if len(td)<5:continue
            history.append(dict(date=date_iso(clean(td[1])),action=clean(td[2]),unit=clean(td[3]),observation=clean(td[4]),documents=[urljoin(url,a.get("href")) for a in tr.xpath(".//a[@href]") if a.get("href") and not a.get("href").startswith(("javascript:","#"))]))
        latest=history[-1] if history else {}
        relevance=any(t in normalized(title) for t in TERMS) or "telecomunicaciones" in normalized(undersecretary)
        key=sha256((normalized(ministry)+"|"+normalized(undersecretary)+"|"+number+"|"+year).encode()).hexdigest()[:20]
        result.append(dict(id=key,number=number,year=year,ministry=ministry,undersecretary=undersecretary,title=title,entry_date=date_iso(entry),status=state,history=history,last_action=latest,relevant=relevance,url=url))
    if not result:raise ValueError("No valid records")
    return result
def capture(path):
    url=BASE+path
    try:
        r=requests.get(url,timeout=20);r.raise_for_status()
        rows=parse(r.content,url)
        return rows,dict(url=url,status="ok",count=len(rows))
    except (requests.RequestException,ValueError) as e:return [],dict(url=url,status="error",error=type(e).__name__)
def collect():
    p=DATA/"curated/cgr-regulations.json";old=read_json(p,{})
    prior={r["id"]:r for r in old.get("items",[])}
    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(capture,PATHS))
    by=dict(prior)
    for rows,info in results:
        for r in rows:
            prev=by.get(r["id"])
            if not prev or (r.get("last_action",{}).get("date") or "",len(r["history"]))>=(prev.get("last_action",{}).get("date") or "",len(prev["history"])):by[r["id"]]=r
    changes=[]
    for k,r in by.items():
        prev=prior.get(k)
        if old and (not prev or (prev["status"],prev["last_action"])!=(r["status"],r["last_action"])):
            changes.append(dict(id=k,title=r["title"],status=r["status"],last_action=r["last_action"],url=r["url"]))
    doc=dict(generated_at=datetime.now().astimezone().isoformat(),sources=[info for _,info in results],items=list(by.values()),changes=changes,baseline=not bool(old))
    atomic_json(p,doc)
    print("CGR",len(by),"regulations;",sum(r["relevant"] for r in by.values()),"digital-relevant;",len(changes),"changes")
def build():
    doc=read_json(DATA/"curated/cgr-regulations.json",{})
    rows=[r for r in doc.get("items",[]) if r["relevant"]]
    rows.sort(key=lambda r:r.get("last_action",{}).get("date") or r["entry_date"],reverse=True)
    atomic_json(SITE/"data/cgr-regulations.json",{**doc,"items":rows,"total_regulations":len(doc.get("items",[]))})
    def e(x):return escape(str(x or ""),quote=True)
    cards=[]
    for r in rows:
        latest=r["last_action"];hist=[]
        for h in r["history"]:
            links=" ".join(f'<a href="{e(u)}">Documento</a>' for u in h["documents"] if u.startswith("https://"))
            hist.append(f'<li>{e(h["date"])} · {e(h["action"])} · {e(h["observation"])} {links}</li>')
        cards.append(f'<article class="weekly-card cgr-card"><p class="weekly-meta">{e(r["number"])} / {e(r["year"])} · {e(r["status"])}</p><h3>{e(r["title"])}</h3><p>{e(r["undersecretary"])} · ingreso {e(r["entry_date"])}</p><p><strong>Última actuación:</strong> {e(latest.get("date"))} · {e(latest.get("action"))} · {e(latest.get("unit"))}</p><details><summary>Historial de tramitación ({len(hist)})</summary><ol>{"".join(hist)}</ol></details><p><a href="{e(r["url"])}">Ficha oficial de Contraloría</a></p></article>')
    from .navigation import header
    page=f"""<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Reglamentos en Contraloría | TechScope Chile</title><link rel="stylesheet" href="../assets/styles.css"><script defer src="../assets/navigation.js"></script></head><body>{header("../","contraloria-reglamentos")}<main class="wrap" id="main"><div class="sector-intro"><h1>Reglamentos en Contraloría</h1><p>Seguimiento previo a la publicación de normas: ingresos, retiros, reingresos, toma de razón y representación.</p></div><p class="data-note">{len(rows)} expedientes de interés digital entre {len(doc.get("items",[]))} reglamentos capturados. No equivale a vigencia legal. La primera captura es una línea base, no un conjunto de novedades.</p><p><a href="{BASE+PATHS[0]}">Fuente original</a> · <a href="../data/cgr-regulations.json">Datos JSON</a></p><div class="weekly-list">{"".join(cards)}</div></main></body></html>"""
    atomic_text(SITE/"contraloria-reglamentos/index.html",page)
if __name__=="__main__":collect()
