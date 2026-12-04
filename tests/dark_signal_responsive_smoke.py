"""Dark Signal candidate browser validation. Build connectivity before running from root."""
from pathlib import Path
import threading,http.server,functools,json,os,re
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
 browser=p.chromium.launch(channel=os.environ.get('TECHSCOPE_BROWSER_CHANNEL','chrome'),headless=True,args=['--no-proxy-server'])
 for width in (1920,1440,1280,1024,768,430,390,360):
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  ctx.route(re.compile(r'https://(?:[^/]+\.)?tile\.openstreetmap\.org/'),lambda route:route.abort())
  page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  for route in ('','datos/','radar/','biblioteca/','ia-datos/','conectividad/'):
   response=page.goto(url+route,wait_until='domcontentloaded',timeout=30000)
   assert response.ok,(route,width,response.status)
   expect(page.locator('main').first).to_be_visible()
   page.evaluate('document.fonts.ready')
   page.wait_for_timeout(100)
   overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
   assert overflow<=1,(route,width,overflow)
   assert not errors,(route,width,errors)
   report.append({'route':route or '/','width':width,'http':response.status,'overflow':overflow,'page_errors':list(errors)})
   if route=='datos/' and width in (390,1440):
    page.locator('#atlas').scroll_into_view_if_needed()
    expect(page.locator('#ds-atlas-geojson')).to_be_visible(timeout=45000)
    with page.expect_download(timeout=20000) as d:page.locator('#ds-atlas-geojson').click()
    j=json.loads(d.value.path().read_text(encoding='utf8'))
    assert j['type']=='FeatureCollection' and len(j['features'])>300
    assert j['metadata']['unit'] and j['metadata']['period']
    assert all(x['geometry'] and 'value' in x['properties'] for x in j['features'])
    report[-1]['geojson_features']=len(j['features'])
    print('GEOJSON PASS',width,len(j['features']),flush=True)
  print('RESPONSIVE PASS',width,flush=True)
  ctx.close()
 browser.close()
server.shutdown()
(out/'iteration5-responsive-qa.json').write_text(json.dumps(report,indent=2),encoding='utf8')
