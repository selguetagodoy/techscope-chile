"""Refresh ANCI visible-text snapshot with a clean, anonymous browser."""
from __future__ import annotations
import argparse
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .storage import ROOT, atomic_json, read_json
from .connectors.browser_snapshot import _official_url, _publication_after_capture

MONTHS = {m:i+1 for i,m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}

def date_from_text(text):
    m=re.fullmatch(r"(\d{1,2}) de ([a-z]+) de (\d{4}) a las (\d{1,2}):(\d{2})",text.strip().lower())
    if not m or m[2] not in MONTHS:
        raise ValueError("Fecha visible de ANCI no reconocida")
    return datetime(int(m[3]),MONTHS[m[2]],int(m[1]),int(m[4]),int(m[5]),tzinfo=ZoneInfo("America/Santiago")).isoformat()

def make_snapshot(source, page_url, rows, now):
    hosts=source["browser_allowed_hosts"]
    _official_url(page_url,hosts,"source_url")
    if not rows: raise ValueError("No se encontraron noticias visibles")
    records={}
    for row in rows:
        title=" ".join(row["title"].split())
        if not title: raise ValueError("Título vacío")
        url=_official_url(row["url"],hosts,"record.url")
        if not re.search(r"/noticias/[^/?#]+/?$",url):
            raise ValueError("Ruta de noticia inesperada")
        published=date_from_text(row["date"])
        if _publication_after_capture(published,now):
            raise ValueError("Publicación futura")
        records[url]={"external_id":url,"url":url,"title":title,
                      "published_at":published,"published_at_text":row["date"],
                      "summary":" ".join(row["summary"].split()),"record_type":"noticia"}
    return {"schema_version":1,"source_id":source["id"],"source_url":page_url,
            "captured_at":now.astimezone(timezone.utc).isoformat(),
            "timezone":"America/Santiago","extraction":"visible_text","records":list(records.values())}

def capture_anci(channel=None):
    from playwright.sync_api import sync_playwright
    source=next(s for s in read_json(ROOT/"config/sources.json",{})["sources"] if s["id"]=="anci-news")
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,**({"channel":channel} if channel else {}))
        try:
            page=browser.new_page()
            response=page.goto(source["url"],wait_until="domcontentloaded",timeout=25000)
            if not response or not response.ok:
                raise RuntimeError(f"ANCI respondió HTTP {response.status if response else 'sin respuesta'}")
            _official_url(page.url,source["browser_allowed_hosts"],"source_url")
            page.locator('a:has(h2):visible').first.wait_for(timeout=10000)
            rows=page.locator('a:has(h2):visible').evaluate_all("""links=>links.filter(a=>a.parentElement.querySelector('time')?.getClientRects().length&&a.href.includes('/noticias/')).map(a=>({title:a.innerText,date:a.parentElement.querySelector('time').innerText.trim(),summary:a.parentElement.querySelector('h3')?.getClientRects().length?a.parentElement.querySelector('h3').innerText:'',url:a.href}))""")
            snapshot=make_snapshot(source,page.url,rows,datetime.now(timezone.utc))
        finally:
            browser.close()
    atomic_json(ROOT/source["browser_capture_path"],snapshot)
    return snapshot

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--channel",default=None,help="Optional locally installed Chromium channel")
    args=parser.parse_args()
    result=capture_anci(args.channel)
    print(f"ANCI: {len(result['records'])} registros visibles; {result['captured_at']}")

if __name__=="__main__":main()
