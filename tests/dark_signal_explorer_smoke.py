"""Dark Signal browser regression. Build the native connectivity route first; run from repository root."""
from pathlib import Path
import threading,http.server,functools,subprocess,sys,os,csv,json
from playwright.sync_api import sync_playwright,expect
root=Path.cwd(); out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(parents=True,exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root/'site')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
report=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True,args=['--no-proxy-server'])
 for width in [1440,390]:
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True,permissions=['clipboard-read','clipboard-write'])
  page=ctx.new_page(); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url+'datos/?indicator=subtel-5g-connections&from=2025-10&to=2026-09&view=line',wait_until='domcontentloaded')
  expect(page.locator('#indicator-select')).to_have_value('subtel-5g-connections',timeout=25000)
  expect(page.locator('#series-from')).to_have_value('2025-10');expect(page.locator('#series-to')).to_have_value('2026-09')
  expect(page.locator('#series-observations tbody tr')).to_have_count(12)
  expect(page.locator('#statistics-chart')).to_be_visible(timeout=15000)
  page.locator('#ds-series-mode').select_option('bar')
  expect(page.locator('#statistics-chart')).to_be_visible()
  assert page.evaluate("Chart.getChart(document.getElementById('statistics-chart')).config.type")=='bar'
  page.locator('#ds-series-mode').select_option('table')
  expect(page.locator('#statistics-chart')).not_to_be_visible()
  expect(page.locator('#series-observations tbody tr').first).to_be_visible()
  page.locator('.ds-export-menu summary').click()
  for id,fmt in [('download-series','csv'),('ds-series-json','json')]:
   with page.expect_download() as d: page.locator('#'+id).click()
   download=d.value;assert download.suggested_filename.endswith('.'+fmt)
   if fmt=='csv':
    with open(download.path(),encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    assert len(rows)==12 and rows[-1]['value']=='11323267'
   else:
    data=json.loads(Path(download.path()).read_text(encoding='utf8'));assert len(data['observations'])==12 and data['observations'][-1]['value']==11323267
  page.locator('#ds-series-mode').select_option('line')
  for id,signature in [('series-svg',b'<svg'),('series-png',b'\x89PNG')]:
   with page.expect_download(timeout=15000) as d:page.locator('#'+id).click()
   assert Path(d.value.path()).read_bytes().startswith(signature)
  page.locator('#ds-series-share').click()
  expect(page.locator('#ds-series-feedback')).to_have_text('Enlace copiado.')
  page.reload(wait_until='domcontentloaded')
  expect(page.locator('#series-from')).to_have_value('2025-10',timeout=25000)
  expect(page.locator('#series-to')).to_have_value('2026-09')
  page.locator('#ds-series-method summary').click()
  expect(page.locator('#ds-series-method dl')).to_be_visible()
  page.locator('#estadisticas').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'explorer-{width}.png'))
  overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
  assert overflow==0 and not errors,(overflow,errors)
  report.append({'width':width,'passed':True,'filtered_rows':12,'exports':['CSV','JSON','SVG','PNG'],'views':['line','bar','table'],'url_reload':True,'overflow':overflow,'errors':errors})
  print('EXPLORER PASS',width,flush=True)
  ctx.close()
 browser.close()
(out/'explorer-functional-qa.json').write_text(json.dumps(report,indent=2),encoding='utf8')
env={**os.environ,'TECHSCOPE_TEST_URL':url,'TECHSCOPE_BROWSER_CHANNEL':'chrome'}
r=subprocess.run([sys.executable,'tests/connectivity_smoke.py'],env=env)
print('CONNECTIVITY_SMOKE_EXIT',r.returncode,flush=True)
server.shutdown()
sys.exit(r.returncode)
