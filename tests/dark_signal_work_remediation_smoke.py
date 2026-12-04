from pathlib import Path
import threading,http.server,functools,json,re,os
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
class Server(http.server.ThreadingHTTPServer):
 def handle_error(self,*args):pass
server=Server(('127.0.0.1',0),functools.partial(Quiet,directory=str(root/'site')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
axe=Path(os.environ['TECHSCOPE_AXE_PATH'])
report=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True,args=['--no-proxy-server'])
 for width in (390,1440):
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  ctx.route(re.compile(r'https://(?:unpkg\.com|cdn\.jsdelivr\.net|fonts\.googleapis\.com|fonts\.gstatic\.com|selguetagodoy\.github\.io|(?:[^/]+\.)?tile\.openstreetmap\.org)/'),lambda r:r.abort())
  page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url,wait_until='domcontentloaded')
  expect(page.locator('.hero-actions a')).to_have_count(2,timeout=15000)
  page.wait_for_timeout(300)
  head=page.locator('.site-header').bounding_box()['height']
  page.screenshot(path=str(out/f'work-remediation-home-{width}.png'))
  print('HOME',width,'header',head,'cta',page.locator('.hero-actions a').count(),flush=True)
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  page.goto(url+'radar/',wait_until='domcontentloaded')
  expect(page.locator('.record-card [data-doc]').first).to_be_visible(timeout=25000)
  page.locator('.record-card [data-doc]').first.click()
  expect(page.locator('#drawer-title')).to_be_visible()
  page.add_script_tag(path=str(axe))
  violations=page.evaluate("""async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})).violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)}))""")
  print('DRAWER',width,violations,flush=True)
  page.screenshot(path=str(out/f'work-remediation-drawer-{width}.png'))
  page.keyboard.press('Escape')
  page.goto(url+'datos/#atlas',wait_until='domcontentloaded')
  expect(page.locator('#indicator-select')).not_to_have_value('',timeout=30000)
  page.locator('#atlas').scroll_into_view_if_needed()
  expect(page.locator('#ds-atlas-geojson')).to_be_visible(timeout=45000)
  assert page.locator('#digital-map .leaflet-interactive').count()>=300
  page.add_script_tag(path=str(axe));av=page.evaluate("""async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})).violations.map(v=>({id:v.id,nodes:v.nodes.slice(0,5).map(n=>n.target)}))""")
  print('ATLAS',width,av,flush=True)
  page.goto(url+'conectividad/',wait_until='domcontentloaded')
  expect(page.locator('#ds-map-status button')).to_be_attached(timeout=30000)
  page.locator('#ds-map-status button').click()
  page.wait_for_function('typeof geoLayer!=="undefined" && geoLayer.getLayers().length>300',timeout=45000)
  assert page.locator('.ts-native-brand img').evaluate('(e)=>e.naturalWidth')>0
  assert page.evaluate('L.version')=='1.9.4'
  assert page.evaluate('d3.version')=='7.9.0'
  page.add_script_tag(path=str(axe));cv=page.evaluate("""async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})).violations.map(v=>({id:v.id,nodes:v.nodes.slice(0,5).map(n=>n.target)}))""")
  print('CONNECTIVITY',width,cv,'errors',errors,flush=True)
  assert not errors,errors
  # Network failures with and without cached statistics.
  page.route(re.compile(r'/data/statistics\.json(?:\.gz)?$'),lambda r:r.abort())
  page.goto(url+'datos/',wait_until='domcontentloaded')
  expect(page.locator('#ds-statistics-status')).to_contain_text('última copia local válida',timeout=25000)
  page.evaluate("localStorage.removeItem('techscope.statistics.last-valid.v1')")
  page.reload(wait_until='domcontentloaded')
  expect(page.locator('#ds-statistics-status')).to_contain_text('Error de carga',timeout=25000)
  expect(page.locator('#indicator-note')).to_contain_text('No se pudo consultar')
  expect(page.locator('#download-series')).to_be_disabled()
  print('OFFLINE PASS',width,flush=True)
  report.append({'width':width,'header_height':head,'cta':2,'drawer_axe':violations,'atlas_axe':av,'connectivity_axe':cv,'local_cdn_blocked':True,'cache_and_error_states':True,'errors':errors})
  ctx.close()
 browser.close()
server.shutdown()
(out/'work-remediation-qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
