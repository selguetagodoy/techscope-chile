from pathlib import Path
import threading,http.server,functools,json,os
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(parents=True,exist_ok=True)
class Q(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Q,directory=str(root/'site')))
threading.Thread(target=s.serve_forever,daemon=True).start()
u='http://127.0.0.1:'+str(s.server_port)+'/datos/'
report=[]
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True)
 for w in (390,1440):
  c=b.new_context(viewport={'width':w,'height':900},accept_downloads=True);page=c.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(u,wait_until='domcontentloaded');expect(page.locator('#indicator-select')).to_have_value('subtel-5g-connections',timeout=25000)
  page.locator('#ds-catalog summary').click()
  expect(page.locator('.ds-catalog-item')).to_have_count(30)
  page.locator('#ds-catalog-q').fill('5g');expect(page.locator('.ds-catalog-item').first).to_be_visible()
  assert 0<page.locator('.ds-catalog-item').count()<30
  page.locator('#ds-catalog-q').fill('zzzzzz');expect(page.locator('.ds-catalog-item')).to_have_count(0)
  page.locator('#ds-catalog-q').fill('5g')
  page.locator('.ds-catalog-item').filter(has_text='Conexiones móviles 5G').first.click()
  expect(page.locator('#indicator-select')).to_have_value('subtel-5g-connections')
  page.get_by_role('button',name='1 año',exact=True).click()
  assert page.locator('#series-from').input_value()=='2025-09'
  assert page.locator('#series-to').input_value()=='2026-09'
  page.locator('#ds-series-compare').select_option('subtel-mobile-internet')
  page.locator('#ds-series-mode').select_option('bar')
  page.locator('.ds-export-menu summary').click()
  with page.expect_download() as d:page.locator('#series-svg').click()
  assert b'#7653A5' in d.value.path().read_bytes()
  with page.expect_download() as d:page.locator('#download-series').click()
  assert d.value.path().stat().st_size>100
  page.locator('.ds-export-menu summary').click()
  page.locator('#ds-advanced summary').click()
  expect(page.locator('.ds-heatmap')).to_be_visible()
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),w
  assert not errors,errors
  page.locator('#estadisticas').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'explorer-improve-{w}.png'))
  report.append({'width':w,'catalog':30,'period':['2025-09','2026-09'],'comparison_svg':True,'csv':True,'heatmap':True,'errors':errors})
  print('PASS',w,flush=True);c.close()
 b.close()
s.shutdown()
(out/'explorer-improve-qa.json').write_text(json.dumps(report,indent=2),encoding='utf8')
