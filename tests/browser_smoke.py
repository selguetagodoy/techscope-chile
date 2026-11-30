"""Browser smoke tests against the generated site or an explicit production URL."""
import os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=os.environ.get("TECHSCOPE_TEST_URL","http://127.0.0.1:8765/").rstrip("/")+"/"
ROUTES=["","radar/","buscar/?q=21.855","datos/","comparador/","calendario/","biblioteca/","obligaciones/","oiv/","ciberseguridad/","ia-datos/","economia-digital/","telecomunicaciones/","data-centers/","homologaciones/","territorio/","licitaciones/","reportes/","fuentes/","voces/","boletin-oficial/","metodologia/"]
with sync_playwright() as p:
    browser=p.chromium.launch(channel=os.environ.get("TECHSCOPE_BROWSER_CHANNEL") or None)
    for width in (360,390,768,1440):
        context=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
        # Do not depend on third-party map tiles or fonts for site smoke tests.
        context.route(re.compile(r"https://(?:[^/]+\.)?tile\.openstreetmap\.org/"),lambda route:route.abort())
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        for route in ROUTES:
            response=page.goto(ROOT+route,wait_until="domcontentloaded",timeout=30000)
            assert response and response.ok,(route,response.status if response else None)
            expect(page.locator("h1:visible")).to_have_count(1,timeout=15000)
            expect(page.locator("main")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(width,route,"overflow")
            print("PASS",width,route or "/",flush=True)
        page.goto(ROOT+"datos/",wait_until="domcontentloaded")
        expect(page.locator("#series-from option").first).to_be_attached(timeout=20000)
        count=page.locator("#series-from option").count()
        assert count>=1
        page.locator("#series-from").select_option(index=max(0,count-3))
        expect(page.locator("#series-observations tbody tr")).to_have_count(min(3,count))
        with page.expect_download() as event:page.locator("#series-svg").click()
        assert event.value.suggested_filename.endswith(".svg")
        page.locator("#map-service").select_option("fixed")
        page.locator("#map-level").select_option("region")
        expect(page.locator("#territory-table button").first).to_be_visible(timeout=20000)
        page.locator("#territory-table button").first.click()
        expect(page.locator("#territory-table button")).to_have_count(1,timeout=15000)
        page.goto(ROOT+"comparador/",wait_until="domcontentloaded")
        expect(page.locator("#compare-chart svg")).to_be_visible(timeout=20000)
        with page.expect_download() as event:page.locator("#compare-png").click()
        assert event.value.suggested_filename.endswith(".png")
        page.goto(ROOT+"licitaciones/",wait_until="domcontentloaded")
        expect(page.locator("#purchases-meta")).to_contain_text("recopiladas",timeout=20000)
        if page.locator("#purchase-search").is_visible():
            page.locator("#purchase-search").fill("no-existe-xyz-987654")
            expect(page.locator("#purchase-kpis strong").first).to_have_text("0")
        assert not errors,errors
        context.close()
    browser.close()
print("Browser smoke tests completed.",flush=True)
