"""Validate the actual integrated connectivity edition before publishing."""
import os, re, csv
from playwright.sync_api import sync_playwright, expect

ROOT=os.environ.get("TECHSCOPE_TEST_URL","http://127.0.0.1:8765/").rstrip("/")+"/"
with sync_playwright() as p:
    browser=p.chromium.launch(channel=os.environ.get("TECHSCOPE_BROWSER_CHANNEL") or None)
    for width in (390,1440):
        context=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
        context.route(re.compile(r"https://(?:[^/]+\.)?tile\.openstreetmap\.org/"),lambda route:route.abort())
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        response=page.goto(ROOT+"conectividad/",wait_until="domcontentloaded",timeout=60000)
        assert response and response.ok
        expect(page.locator("#trend-adoption svg")).to_be_visible(timeout=30000)
        expect(page.locator("#comparison-visual .compare-history svg")).to_be_visible(timeout=45000)
        ticks=page.locator("#trend-adoption .chart-x-axis .tick text").all_text_contents()
        assert ticks and len(ticks)==len(set(ticks)),ticks
        expect(page.locator("#map-scale")).to_have_value("quantile")
        page.locator("#compare-a").select_option("13101")
        page.locator("#compare-b").select_option("5101")
        page.locator("#compare-c").select_option("14101")
        page.locator("#tests-filter").select_option("100")
        expect(page.locator(".compare-history .history-legend span")).to_have_count(4)
        expect(page.locator(".compare-history svg path[stroke-dasharray]")).to_have_count(1)
        expect(page.locator(".compare-history tbody tr").first).to_be_attached()
        with page.expect_download() as event:
            page.locator("#compare-export").click()
        with open(event.value.path(),encoding="utf-8-sig",newline="") as handle:
            rows=list(csv.DictReader(handle))
        assert len(rows)==3 and all(row["min_tests"]=="100" for row in rows)
        expect(page.locator(".scatter-panel .scatter-callout")).to_have_count(2)
        expect(page.locator(".scatter-panel .scatter-examples")).to_have_count(2)
        with page.expect_download() as event:
            page.locator(".history-csv").click()
        with open(event.value.path(),encoding="utf-8-sig",newline="") as handle:
            history=list(csv.DictReader(handle))
        periods={row["periodo"] for row in history}
        assert len(periods)>=2 and len(history)==len(periods)*3
        assert all(row["min_tests"]=="100" for row in history)
        assert {row["comuna"] for row in history}=={"13101","05101","14101"}
        assert all(row["comunas_referencia"] for row in history)
        for ext in ("SVG","PNG"):
            with page.expect_download(timeout=20000) as event:
                page.locator(".compare-history").get_by_role("button",name="Descargar "+ext).click()
            with open(event.value.path(),"rb") as handle:
                data=handle.read()
            if ext=="SVG":
                assert b"Referencia Chile" in data and b"Santiago" in data and b"Fuente:" in data
                assert b"100 tests" in data
            else:
                assert data.startswith(bytes.fromhex("89504e470d0a1a0a"))
                assert int.from_bytes(data[16:20],"big")==2400
        for chart in ("trend-adoption","trend-quality"):
            for ext in ("SVG","PNG"):
                with page.expect_download(timeout=20000) as event:
                    page.locator("#"+chart).get_by_role("button",name="Descargar "+ext).click()
                assert event.value.suggested_filename.endswith("."+ext.lower())
                with open(event.value.path(),"rb") as handle:
                    data=handle.read()
                if ext=="SVG":
                    assert b"TECHSCOPE CHILE" in data and b"Fuente:" in data and b"<svg" in data
                else:
                    assert data.startswith(bytes.fromhex("89504e470d0a1a0a"))
        if width<720:
            index=page.locator(".mobile-section-index")
            expect(index).to_be_visible()
            index.locator("summary").click()
            expect(index.locator("nav a:visible")).to_have_count(9)
            index.locator('a[href="#territorial-comparison"]').click()
            assert index.get_attribute("open") is None
        page.locator("#atlas-open").click()
        expect(page.locator("#atlas-workspace")).to_be_visible(timeout=30000)
        expect(page.locator("#atlas-metric option")).to_have_count(57)
        expect(page.locator("#atlas-ranking tbody tr")).to_have_count(345)
        page.locator("#atlas-search").fill("13101")
        expect(page.locator("#atlas-ranking tbody tr")).to_have_count(1)
        page.locator("#atlas-ranking tbody button").click()
        expect(page.locator("#atlas-detail h3")).to_contain_text("Santiago")
        with page.expect_download() as event:
            page.locator("#atlas-export").click()
        with open(event.value.path(),encoding="utf-8-sig",newline="") as handle:
            atlas=list(csv.DictReader(handle))
        assert len(atlas)==1 and atlas[0]["codigo_comuna"]=="13101"
        expect(page.locator("#rnc-almacen-datos")).to_be_visible()
        with page.expect_download() as event:
            page.locator("#rnc-almacen-datos").get_by_role("link",name="Descargar todas las matrices RNC (ZIP)").click()
        import zipfile
        with zipfile.ZipFile(event.value.path()) as archive:
            assert archive.testzip() is None
            assert "research-warehouse/estaciones_long_2024_2025.csv" in archive.namelist()
            assert "atlas_comunal_integrado.csv" in archive.namelist()
        with page.expect_download() as event:
            page.locator("#rnc-almacen-datos").get_by_role("link",name="Descargar 155 fuentes complementarias (ZIP)").click()
        with zipfile.ZipFile(event.value.path()) as archive:
            assert len(archive.namelist())==156 and archive.testzip() is None
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth+1"),width
        assert not errors,errors
        print("PASS connectivity",width,flush=True)
        context.close()
    browser.close()
