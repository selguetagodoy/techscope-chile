"""Dark Signal candidate browser validation. Build connectivity before running from root."""
from pathlib import Path
import threading,http.server,functools,json,os,zipfile,xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright,expect
root=Path.cwd();out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR',str(Path.home()/'techscope-dark-signal-evidence')));out.mkdir(exist_ok=True)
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
 for width in (390,1440):
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url+'datos/?indicator=subtel-5g-connections&from=2025-10&to=2026-09&view=line&compare=subtel-mobile-internet',wait_until='domcontentloaded')
  expect(page.locator('#ds-series-compare')).to_have_value('subtel-mobile-internet',timeout=25000)
  expect(page.locator('#ds-advanced summary')).to_be_visible()
  page.locator('#ds-advanced summary').click()
  expect(page.locator('.ds-histogram')).to_be_visible()
  assert sum(int(x) for x in page.locator('.ds-histogram strong').all_text_contents())==12
  expect(page.locator('.ds-heatmap tbody tr')).to_have_count(2)
  with page.expect_download() as d:page.locator('#ds-series-xlsx').click()
  path=d.value.path();assert d.value.suggested_filename.endswith('.xlsx')
  with zipfile.ZipFile(path) as z:
   assert z.testzip() is None
   for n in z.namelist():ET.fromstring(z.read(n))
   ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
   sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
   rows=sheet.findall('.//x:row',ns);assert len(rows)==13
   assert rows[-1].find("x:c[@r='B13']/x:v",ns).text=='11323267'
   assert rows[-1].find("x:c[@r='C13']/x:v",ns) is not None
  try:
   import openpyxl
   wb=openpyxl.load_workbook(path.open('rb'),read_only=True)
   assert wb.sheetnames==['Observaciones','Metadatos']
   assert wb['Observaciones']['B13'].value==11323267
   wb.close()
  except ImportError:pass
  page.locator('.ds-export-menu summary').click()
  for mode in ('line','bar'):
   page.locator('#ds-series-mode').select_option(mode)
   for id,signature in [('series-svg',b'<svg'),('series-png',b'\x89PNG')]:
    with page.expect_download(timeout=15000) as d:page.locator('#'+id).click()
    raw=Path(d.value.path()).read_bytes()
    assert raw.startswith(signature)
    if id=='series-svg':assert b'#7653A5' in raw
  assert not errors,errors
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  page.locator('#ds-advanced').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'iteration5-advanced-{width}.png'))
  report.append({'width':width,'xlsx_valid_zip_and_xml':True,'numeric_cell':11323267,'heatmap_years':2,'histogram_total':12,'comparison_svg_png':['line','bar'],'errors':errors})
  print('ADVANCED PASS',width,flush=True);ctx.close()
 browser.close()
server.shutdown()
(out/'iteration5-advanced-qa.json').write_text(json.dumps(report,indent=2),encoding='utf8')
