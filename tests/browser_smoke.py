"""Browser smoke tests against the generated site or an explicit production URL."""
import os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=os.environ.get("TECHSCOPE_TEST_URL","http://127.0.0.1:8765/").rstrip("/")+"/"
ROUTES=["","radar/","buscar/?q=21.855","datos/","comparador/","calendario/","biblioteca/","obligaciones/","oiv/","ciberseguridad/","ia-datos/","economia-digital/","telecomunicaciones/","data-centers/","inteligencia-empresarial/","homologaciones/","territorio/","licitaciones/","reportes/","fuentes/","voces/","boletin-oficial/","metodologia/"]
with sync_playwright() as p:
    browser=p.chromium.launch(channel=os.environ.get("TECHSCOPE_BROWSER_CHANNEL") or None)
    for width in (360,390,768,1440):
        context=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
        # Do not depend on third-party map tiles or fonts for site smoke tests.
        context.route(re.compile(r"https://(?:[^/]+\.)?tile\.openstreetmap\.org/"),lambda route:route.abort())
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda error:errors.append(error.stack or str(error)))
        for route in ROUTES:
            response=page.goto(ROOT+route,wait_until="domcontentloaded",timeout=30000)
            assert response and response.ok,(route,response.status if response else None)
            expect(page.locator("h1:visible")).to_have_count(1,timeout=15000)
            expect(page.locator("main")).to_be_visible()
            if route in {"inteligencia-empresarial/","data-centers/","telecomunicaciones/","economia-digital/","ia-datos/","ciberseguridad/"}:
                expect(page.locator(".sector-intelligence .intel-card").first).to_be_visible(timeout=15000)
                if route in {"data-centers/","ia-datos/","ciberseguridad/"}:
                    control=page.locator(".sector-intelligence input[type=search]")
                    control.fill("no-existe-xyz-987654")
                    expect(page.locator(".sector-intelligence .intel-filters [role=status]")).to_contain_text("0 de ")
                    control.clear()
                if route=="data-centers/":
                    expect(page.locator(".dc-map svg path").first).to_be_attached(timeout=15000)
                    expect(page.locator(".dc-map-legend button").first).to_be_visible()
                    page.locator(".dc-map-legend button").first.click()
                    expect(page.locator(".dc-map-details h4")).to_be_visible()
                    expect(page.locator(".dc-evidence tbody tr")).to_have_count(5)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(width,route,"overflow")
            print("PASS",width,route or "/",flush=True)
        page.goto(ROOT,wait_until="domcontentloaded")
        expect(page.locator("#editorial-home")).to_be_visible()
        agenda=page.locator("#editorial-home details.weekly-card")
        if agenda.count():
            # The current week can be empty, with valid events in the collapsed next week.
            first=agenda.first
            for summary in first.locator("xpath=ancestor::details[not(@open)]/summary").all():
                if summary.is_visible():
                    summary.click()
            expect(first.locator("summary")).to_be_visible()
            if first.get_attribute("open") is None:
                first.locator("summary").click()
            expect(first).to_have_attribute("open","")
            expect(first.locator("a").first).to_be_visible()
        atlas_requests=[]
        def track_atlas(request):
            if any(x in request.url for x in ("territories.topojson","digital-inclusion.json","leaflet.js")):atlas_requests.append(request.url)
        page.on("request",track_atlas)
        page.goto(ROOT+"datos/",wait_until="domcontentloaded")
        expect(page.locator("#series-from option").first).to_be_attached(timeout=20000)
        assert not atlas_requests, ("atlas loaded before navigation",atlas_requests)
        count=page.locator("#series-from option").count()
        assert count>=1
        page.locator("#series-from").select_option(index=max(0,count-3))
        expect(page.locator("#series-observations tbody tr")).to_have_count(min(3,count))
        expect(page.locator("#series-svg")).to_be_disabled()
        page.locator('.ds-export-menu summary').click()
        with page.expect_download() as event:page.locator("#download-series").click()
        assert event.value.suggested_filename.endswith(".csv")
        page.locator("#series-reset").click()
        if count<8:
            # Find an indicator with enough observations for graphical export.
            for option in page.locator("#indicator-select option").all():
                page.locator("#indicator-select").select_option(option.get_attribute("value"))
                if page.locator("#series-from option").count()>=8:
                    break
        expect(page.locator("#series-svg")).to_be_enabled(timeout=15000)
        with page.expect_download() as event:page.locator("#series-svg").click()
        assert event.value.suggested_filename.endswith(".svg")
        page.locator("#atlas").scroll_into_view_if_needed()
        expect(page.locator("#digital-map .leaflet-pane").first).to_be_attached(timeout=20000)
        expect(page.locator("#inclusion-a option")).to_have_count(346,timeout=20000)
        page.remove_listener("request",track_atlas)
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
