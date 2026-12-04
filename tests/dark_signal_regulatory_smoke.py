"""Dark Signal browser regression. Build the native connectivity route first; run from repository root."""
from pathlib import Path
import threading,http.server,functools,json,csv,os
from playwright.sync_api import sync_playwright,expect
root=Path.cwd(); out=Path(os.environ.get('TECHSCOPE_EVIDENCE_DIR','dark-signal-evidence'));out.mkdir(parents=True,exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root/'site')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(server.server_port)+'/'
results=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel='chrome',headless=True,args=['--no-proxy-server'])
 for width in (1440,390):
  ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
  page=ctx.new_page(); errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
  page.goto(url+'radar/',wait_until='domcontentloaded')
  expect(page.locator('#ds-radar-mode')).to_be_visible(timeout=25000)
  expect(page.locator('#record-list .record-card').first).to_be_visible(timeout=25000)
  count=page.locator('#record-list .record-card').count()
  page.locator('#ds-radar-mode').select_option('table')
  expect(page.locator('.ds-radar-table tbody tr')).to_have_count(count)
  expect(page.locator('.ds-radar-table tbody tr a').first).to_be_visible()
  if not page.locator('#download-filtered').is_visible(): page.locator('.ts-radar-filter summary').click()
  with page.expect_download() as d:page.locator('#download-filtered').click()
  with open(d.value.path(),encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
  assert len(rows)>=count
  page.locator('#ds-radar-mode').select_option('cards')
  expect(page.locator('#record-list .record-card')).to_have_count(count)
  page.locator('#ds-radar-mode').select_option('table')
  page.locator('#record-list').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'radar-table-{width}.png'))
  assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
  page.goto(url+'calendario/',wait_until='domcontentloaded')
  expect(page.locator('#agenda-view')).to_be_visible(timeout=25000)
  old=page.locator('#reg-month').input_value()
  page.locator('#agenda-next').click()
  new=page.locator('#reg-month').input_value()
  assert old!=new,(old,new)
  page.locator('#agenda-prev').click()
  assert page.locator('#reg-month').input_value()==old
  page.locator('#agenda-view').select_option('week')
  expect(page.locator('.month-view')).not_to_be_visible()
  page.locator('#agenda-view').select_option('month')
  expect(page.locator('.month-view')).to_be_visible()
  page.locator('.month-view').scroll_into_view_if_needed()
  page.screenshot(path=str(out/f'agenda-{width}.png'))
  assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
  page.goto(url+'conectividad/',wait_until='domcontentloaded')
  expect(page.locator('#trend-adoption svg')).to_be_visible(timeout=30000)
  colors=page.evaluate("""async()=>{await document.fonts.ready;return {bg:getComputedStyle(document.body).backgroundColor,hero:getComputedStyle(document.querySelector('.hero')).color,font:getComputedStyle(document.body).fontFamily,fonts:[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family),overflow:document.documentElement.scrollWidth-innerWidth}}""")
  assert colors['bg']=='rgb(5, 11, 18)' and colors['overflow']==0,colors
  page.screenshot(path=str(out/f'connectivity-dark-{width}.png'))
  assert not errs,errs
  results.append({'width':width,'radar_rows':count,'csv_records':len(rows),'month_navigation':True,'connectivity':colors,'errors':errs})
  print('PASS REGULATORY AND CONNECTIVITY VISUAL',width,colors,flush=True)
  ctx.close()
 browser.close()
server.shutdown()
(out/'ds-regulatory-qa.json').write_text(json.dumps(results,indent=2),encoding='utf8')
