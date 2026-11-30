const {chromium}=require('@playwright/test');
const {AxeBuilder}=require('@axe-core/playwright');
const fs=require('fs'), path=require('path');
const root=new URL(process.argv[2]||'https://selguetagodoy.github.io/techscope-chile/');
const output=process.env.QUALITY_OUTPUT||'quality-reports';
const max=Number(process.env.QUALITY_MAX_PAGES||6);
const routeKey=u=>new URL(u).pathname.replace(/[^a-z0-9]+/gi,'-').replace(/^-|-$/g,'')||'home';
async function main(){
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.CI?{}:{channel:'chrome'})});
 const context=await browser.newContext({viewport:{width:1440,height:900}});
 const pending=[root.href],seen=new Set(),results=[];
 try{while(pending.length&&seen.size<max){
  const url=pending.shift();if(seen.has(url))continue;seen.add(url);
  const page=await context.newPage(), errors=[], failures=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400&&new URL(r.url()).origin===root.origin)failures.push({url:r.url(),status:r.status()})});
  const row={url,errors,failures};results.push(row);
  try{
   const response=await page.goto(url,{waitUntil:'domcontentloaded',timeout:30000});row.status=response?.status();
   await page.waitForTimeout(1200);
   row.title=await page.title();
   const links=await page.locator('a[href]').evaluateAll(a=>a.map(x=>x.href));
   for(const l of links){try{const u=new URL(l);u.hash='';u.search='';if(u.origin===root.origin&&u.pathname.startsWith(root.pathname)&&(/\/$|\.html$/i.test(u.pathname))&&!seen.has(u.href)&&!pending.includes(u.href))pending.push(u.href)}catch{}}
   const name=routeKey(url);
   const axe=await new AxeBuilder({page}).analyze();
   row.violations=axe.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}));
   await page.screenshot({path:path.join(output,name+'-desktop.png'),fullPage:true,timeout:15000,animations:'disabled'});
   row.desktopOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);
   row.searchControls=await page.locator('input[type=search],input[placeholder*="uscar" i],[role=searchbox]').count();
   row.filterControls=await page.locator('select,[role=combobox]').count();
   row.charts=await page.locator('canvas,svg[role=img]').count();
   row.emptyCanvases=await page.locator('canvas').evaluateAll(nodes=>nodes.filter(n=>!n.width||!n.height).length);
   await page.setViewportSize({width:390,height:844});await page.waitForTimeout(300);
   row.mobileOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);
   await page.screenshot({path:path.join(output,name+'-mobile.png'),fullPage:true,timeout:15000,animations:'disabled'});
  }catch(e){row.auditError=e.message}
  finally{await page.close()}
  console.log(JSON.stringify({url,status:row.status,violations:row.violations?.length,mobileOverflow:row.mobileOverflow,error:row.auditError}));
 }}finally{await browser.close()}
 fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(results,null,2));
 const lines=['# Web quality audit','',...results.map(r=>'- '+r.url+' | HTTP '+(r.status??'?')+' | axe: '+(r.violations?.length??'?')+' | mobile overflow: '+(r.mobileOverflow??'?')+' | JS errors: '+r.errors.length+(r.auditError?' | '+r.auditError:''))];
 fs.writeFileSync(path.join(output,'summary.md'),lines.join('\n'));
 if(results.some(r=>r.auditError||!r.status||r.status>=400))process.exitCode=1;
}
main().catch(e=>{console.error(e);process.exitCode=1});
