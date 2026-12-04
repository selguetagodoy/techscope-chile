"""Dark Signal browser regression; run from repository root after building connectivity."""
from pathlib import Path
import threading,http.server,functools,subprocess,sys,os,json,re
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(parents=True,exist_ok=True);out.mkdir(exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
class Server(http.server.ThreadingHTTPServer):
 def handle_error(self,*args):pass
server=Server(('127.0.0.1',0),functools.partial(Quiet,directory=str(root/'site')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
result=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True,args=['--no-proxy-server'])
 for width in (390,1440):
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  ctx.route(re.compile(r'https://(?:[^/]+\.)?tile\.openstreetmap\.org/'),lambda route:route.abort())
  page=ctx.new_page();errors=[];requests=[]
  page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url))
  page.goto(url+'conectividad/',wait_until='domcontentloaded')
  expect(page.locator('#compare-a')).to_be_attached(timeout=30000)
  assert not any('chile_communes.geojson' in x for x in requests),requests
  expect(page.locator('#ds-map-status button')).to_be_attached()
  page.locator('#ds-map-status button').click()
  page.wait_for_function('typeof geoLayer!=="undefined" && geoLayer.getLayers().length>300',timeout=45000)
  initial=page.evaluate('()=>{window.__dsLayerReference=geoLayer;return geoLayer.getLayers().length}')
  page.locator('#map-scale').select_option('continuous')
  assert page.evaluate('geoLayer===window.__dsLayerReference')
  page.locator('#region-filter').select_option('13')
  assert page.evaluate('geoLayer===window.__dsLayerReference')
  expect(page.locator('.legend')).to_contain_text('Intervalos de igual amplitud')
  page.locator('#commune-search').fill('Santiago');page.locator('#commune-search').press('Tab')
  page.wait_for_function('selectedCommuneCode===13101')
  expect(page.locator('.leaflet-popup-content')).to_contain_text('Santiago')
  assert not errors,errors
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  page.locator('#map').scroll_into_view_if_needed();page.screenshot(path=str(out/f'iteration3-map-{width}.png'))
  result.append({'width':width,'geometry_deferred':True,'layers':initial,'layer_reused':True,'region_filter':True,'commune_search':True,'errors':errors})
  print('MAP PASS',width,initial,flush=True)
  ctx.close()
 browser.close()
(out/'iteration3-map-qa.json').write_text(json.dumps(result,indent=2),encoding='utf8')
env={**os.environ,'TECHSCOPE_TEST_URL':url,'TECHSCOPE_BROWSER_CHANNEL':'chrome'}
r=subprocess.run([sys.executable,'tests/connectivity_smoke.py'],env=env)
print('CONNECTIVITY REGRESSION EXIT',r.returncode,flush=True)
server.shutdown()
sys.exit(r.returncode)
