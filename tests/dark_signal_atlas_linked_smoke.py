from pathlib import Path
import http.server,threading,functools,json,re,os
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR',str(Path.home()/'techscope-dark-signal-evidence')));out.mkdir(parents=True,exist_ok=True)
class Q(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
class S(http.server.ThreadingHTTPServer):
 def handle_error(self,*a):pass
server=S(('127.0.0.1',0),functools.partial(Q,directory=str(root/'site')));threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
results=[]
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True)
 for width in (390,1440):
  c=b.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  c.route(re.compile(r'https://(?:[^/]+\.)?tile\.openstreetmap\.org/'),lambda r:r.abort())
  page=c.new_page();errors=[];requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url))
  page.goto(url+'conectividad/?atlas_metric=siet_5g&atlas_q=13101&atlas_cut=13101#atlas-integrado',wait_until='domcontentloaded')
  expect(page.locator('#atlas-workspace')).to_be_visible(timeout=30000)
  expect(page.locator('#atlas-ranking tbody tr')).to_have_count(1)
  expect(page.locator('#atlas-detail h3')).to_contain_text('Santiago')
  expect(page.locator('#atlas-map .leaflet-pane').first).to_be_attached(timeout=30000)
  assert any('chile_communes.geojson.gz' in r for r in requests)
  expect(page.locator('#atlas-search')).to_have_value('13101')
  page.reload(wait_until='domcontentloaded')
  expect(page.locator('#atlas-detail h3')).to_contain_text('Santiago',timeout=30000)
  page.get_by_role('button',name='Restablecer filtros',exact=True).click()
  expect(page.locator('#atlas-ranking tbody tr')).to_have_count(345)
  page.locator('#atlas-search').fill('5101')
  expect(page.locator('#atlas-ranking tbody tr')).to_have_count(1)
  page.locator('#atlas-ranking tbody button').click()
  expect(page.locator('#atlas-detail h3')).to_contain_text('Valpara')
  with page.expect_download() as d:page.locator('#atlas-export').click()
  assert '05101' in d.value.path().read_text(encoding='utf-8-sig')
  page.locator('#atlas-workspace').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'atlas-linked-{width}.png'))
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
  assert not errors,errors
  results.append({'width':width,'deep_link':True,'compressed_geometry':True,'selection_reload':True,'reset':True,'csv':True,'errors':errors})
  print('ATLAS PASS',width,flush=True);c.close()
 b.close()
server.shutdown();(out/'atlas-linked-qa.json').write_text(json.dumps(results,indent=2),encoding='utf8')
