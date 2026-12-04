"""Local workspace smoke; run from repository root. Optional axe installation in TEMP/techscope-ds-audit."""
from pathlib import Path
import threading,http.server,functools,json,csv,os,tempfile
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(parents=True,exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root/'site')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
routes=['biblioteca','obligaciones','oiv','homologaciones','buscar','reportes','boletin-oficial','contraloria-reglamentos','voces','fuentes','metodologia','licitaciones','comparador','dashboard','calendario']
axe=Path(os.environ.get('TECHSCOPE_AXE_PATH',str(Path(tempfile.gettempdir())/'techscope-ds-audit/node_modules/axe-core/axe.min.js')))
results=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True,args=['--no-proxy-server'])
 for route in routes:
  for width in (390,1440):
   ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
   page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   response=page.goto(url+route+'/',wait_until='domcontentloaded',timeout=30000)
   assert response.ok
   expect(page.locator('main.ds-workspace')).to_be_attached()
   if route in ('biblioteca','obligaciones','oiv'):
    expect(page.locator('.ds-reg-facet').first).to_be_visible(timeout=20000)
    page.locator('.ds-reg-facet').first.click()
    expect(page.locator('.ds-reg-facet').first).to_have_attribute('aria-pressed','true')
    with page.expect_download() as d:page.get_by_role('button',name='JSON filtrado').click()
    j=json.loads(Path(d.value.path()).read_text(encoding='utf8'))
    assert j['selection_count']==len(j['items'])>0
    with page.expect_download() as d:page.locator('#reg-export').click()
    with open(d.value.path(),encoding='utf-8-sig',newline='') as f: n=len(list(csv.reader(f)))-1
    assert n==j['selection_count'],(route,n,j['selection_count'])
    page.reload(wait_until='domcontentloaded')
    expect(page.locator('.ds-reg-facet').first).to_have_attribute('aria-pressed','true',timeout=20000)
    page.get_by_role('button',name='Limpiar filtros').click()
    expect(page.locator('.ds-reg-facet').first).to_have_attribute('aria-pressed','false')
   elif route=='buscar':
    page.get_by_role('textbox',name='Consulta de búsqueda').fill('5g') if page.get_by_role('textbox',name='Consulta de búsqueda').count() else page.get_by_role('searchbox',name='Consulta de búsqueda').fill('5g')
    page.locator('form.ds-archive-tools button').click()
    expect(page.locator('.search-group h3').filter(has_text='Series estadísticas')).to_be_visible(timeout=20000)
    expect(page.locator('a[href*="indicator=subtel-5g-connections"]').first).to_be_visible()
   elif route=='homologaciones':
    expect(page.locator('#rows tr').first).to_be_visible(timeout=20000)
    page.locator('#q').fill('zzzz-nonexistent')
    page.get_by_role('button',name='Limpiar filtros').click()
    expect(page.locator('#q')).to_have_value('')
    with page.expect_download() as d:page.get_by_role('button',name='JSON filtrado').click()
    j=json.loads(Path(d.value.path()).read_text(encoding='utf8'));assert j['selection_count']==len(j['items'])>0
   elif route in ('boletin-oficial','contraloria-reglamentos','voces'):
    expect(page.locator('.ds-archive-tools input')).to_be_visible()
    page.locator('.ds-archive-tools input').fill('zzzz-inexistente')
    expect(page.locator('.ds-archive-tools [role=status]')).to_contain_text('0 de')
    page.locator('.ds-archive-tools button').click()
   elif route=='reportes':
    expect(page.locator('.report-edition').first).to_be_visible(timeout=20000)
    expect(page.locator('#ds-report-query')).to_be_visible(timeout=20000)
    page.locator('#ds-report-query').fill('zzzz-noexiste')
    expect(page.locator('.report-count')).to_contain_text('0 de 0')
    page.reload(wait_until='domcontentloaded')
    expect(page.locator('#ds-report-query')).to_have_value('zzzz-noexiste',timeout=20000)
    page.locator('#ds-report-reset').click()
    expect(page.locator('.report-lead')).to_be_visible()
   page.evaluate('document.fonts.ready')
   page.wait_for_timeout(200)
   overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
   if width==390 and axe.is_file():
    page.add_script_tag(path=str(axe))
    r=json.loads(page.evaluate("""async()=>JSON.stringify(await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}}))"""))
    issues=[(v['id'],len(v['nodes'])) for v in r['violations']]
    (out/f'iteration4-axe-{route}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
   else:issues=None
   page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/f'iteration4-{route}-{width}.png'))
   assert overflow<=1,(route,width,overflow)
   assert not errors,(route,width,errors)
   print('WORKSPACE',route,width,'overflow',overflow,'axe',issues,'errors',errors,flush=True)
   results.append({'route':route,'width':width,'overflow':overflow,'axe':issues,'errors':errors})
   ctx.close()
 browser.close()
server.shutdown()
(out/'iteration4-workspace-qa.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
