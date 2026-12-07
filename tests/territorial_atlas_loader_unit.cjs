const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../src/techscope/territorial_atlas_loader.js'), 'utf8');
function harness(search='', readyState='loading') {
  const callbacks=new Map(),events=new Map(),scripts=[];
  let activations=0;
  const status={textContent:''};
  const button={disabled:false,onclick:null,addEventListener:(k,f)=>callbacks.set(k,f),removeEventListener:(k,f)=>{if(callbacks.get(k)===f)callbacks.delete(k)},click(){if(this.disabled)return;const handler=this.onclick;callbacks.get('click')?.();handler?.()}};
  const document={readyState,currentScript:{dataset:{atlasSrc:'assets/territorial-atlas.js?v=abc'}},getElementById:id=>id==='atlas-open'?button:status,addEventListener:(k,f)=>events.set(k,f),createElement:()=>({remove(){this.removed=true}}),head:{append:s=>scripts.push(s)}};
  vm.runInNewContext(source,{document,window:{location:{search}},URLSearchParams});
  return {button,status,scripts,ready:()=>events.get('DOMContentLoaded')?.(),complete(){button.onclick=()=>activations++;if(search)button.click();scripts.at(-1).onload()},get activations(){return activations}};
}
let h=harness();h.ready();assert.equal(h.scripts.length,0);h.button.click();h.button.click();assert.equal(h.scripts.length,1);assert.equal(h.button.disabled,true);h.complete();assert.equal(h.activations,1);assert.equal(h.button.disabled,false);
h=harness('?atlas_metric=no_internet');assert.equal(h.scripts.length,0);h.ready();assert.equal(h.scripts.length,1);h.complete();assert.equal(h.activations,1);
h=harness();h.button.click();assert.equal(h.scripts.length,0);h.ready();h.scripts[0].onerror();assert.equal(h.button.disabled,false);assert.equal(h.scripts[0].removed,true);h.button.click();assert.equal(h.scripts.length,2);h.complete();assert.equal(h.activations,1);
h=harness('','complete');h.button.click();h.scripts[0].onload();assert.equal(h.button.disabled,false);assert.match(h.status.textContent,/Reintentar/);
console.log(JSON.stringify({scenarios:4,result:'passed',environment:process.version,source:'Atlas loader; mocked DOM, actual Node VM and URLSearchParams'}));
