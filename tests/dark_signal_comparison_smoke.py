"""Dark Signal browser regression; run from repository root after building connectivity."""
from pathlib import Path
import threading,http.server,functools,json,os,csv
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(parents=True,exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
class Server(http.server.ThreadingHTTPServer):
 def handle_error(self,*args):pass
server=Server(('127.0.0.1',0),functools.partial(Quiet,directory=str(root/'site')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
report=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True,args=['--no-proxy-server'])
 for width in (390,1440):
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url+'datos/?indicator=subtel-5g-connections&from=2025-10&to=2026-09&view=line&compare=subtel-mobile-internet',wait_until='domcontentloaded')
  expect(page.locator('#ds-series-compare')).to_have_value('subtel-mobile-internet',timeout=25000)
  expect(page.locator('#ds-series-comparison-panel tbody tr')).to_have_count(12)
  page.wait_for_function("window.Chart && Chart.getChart(document.getElementById('statistics-chart'))?.data.datasets.length===2")
  assert page.evaluate("Chart.getChart(document.getElementById('statistics-chart')).data.datasets[1].data.length") == 12
  assert not page.locator('#series-svg').is_enabled()
  with page.expect_download() as d: page.locator('#ds-compare-csv').click()
  with open(d.value.path(),encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
  assert len(rows)==12 and rows[-1]['primary_value']=='11323267' and rows[-1]['secondary_value']
  assert rows[-1]['period']=='2026-09'
  page.locator('#ds-series-mode').select_option('bar')
  assert page.evaluate("Chart.getChart(document.getElementById('statistics-chart')).config.type")== 'bar'
  page.locator('#ds-series-mode').select_option('table')
  expect(page.locator('#ds-series-comparison-panel tbody tr').first).to_be_visible()
  page.reload(wait_until='domcontentloaded')
  expect(page.locator('#ds-series-compare')).to_have_value('subtel-mobile-internet',timeout=25000)
  expect(page.locator('#ds-series-mode')).to_have_value('table')
  page.locator('#ds-series-mode').select_option('line')
  page.locator('#ds-series-compare').select_option('')
  expect(page.locator('#ds-series-comparison-panel')).not_to_be_visible()
  expect(page.locator('#series-svg')).to_be_enabled()
  assert not errors,errors
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  page.locator('#ds-series-compare').select_option('subtel-mobile-internet')
  page.locator('#statistics-chart').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'iteration3-comparison-{width}.png'))
  report.append({'width':width,'paired_periods':12,'csv_rows':len(rows),'comparison_restored':True,'errors':errors})
  print('COMPARISON PASS',width,flush=True)
  ctx.close()
 browser.close()
server.shutdown()
(out/'iteration3-comparison-qa.json').write_text(json.dumps(report,indent=2),encoding='utf8')
