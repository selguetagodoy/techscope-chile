(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const normalize = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const editorialTitle = (value) => {
    let raw=String(value||'Documento').trim();
    const letters=[...raw].filter(c=>/\p{L}/u.test(c));
    if(letters.length>=12){
      const upper=letters.filter(c=>c===c.toLocaleUpperCase('es-CL')&&c!==c.toLocaleLowerCase('es-CL')).length;
      if(upper/letters.length>=.78){
        raw=raw.toLocaleLowerCase('es-CL').replace(/(^|[.!?]\s+)(\p{L})/gu,(_,prefix,letter)=>prefix+letter.toLocaleUpperCase('es-CL'));
        for(const acronym of ['N°','NCG','CMF','FNE','TDLC','SUBTEL','ISP','ANCI','S.A.','SpA'])raw=raw.split(acronym.toLocaleLowerCase('es-CL')).join(acronym);
      }
    }
    return raw;
  };
  const dayFormatter=new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',day:'2-digit',month:'short',year:'numeric'});
  const fmtDate = (v) => {
    if (!v) return 'Fecha no declarada';
    const raw=String(v), normalizedDate=/^\d{4}-\d{2}-\d{2}$/.test(raw)?`${raw}T12:00:00Z`:/^\d{4}-\d{2}$/.test(raw)?`${raw}-15T12:00:00Z`:raw;
    const d = new Date(normalizedDate);
    if (Number.isNaN(d.getTime())) return esc(v);
    const label=dayFormatter.format(d).replaceAll('.','');
    if(/[T ]\d{2}:\d{2}/.test(raw)){const time=new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(d);return label+', '+time+' h de Chile';}
    return label;
  };
  const numberFormats=new Map(); const nf=(digits,fixed=false)=>{const key=digits+':'+fixed;if(!numberFormats.has(key))numberFormats.set(key,new Intl.NumberFormat('es-CL',fixed?{minimumFractionDigits:digits,maximumFractionDigits:digits}:{maximumFractionDigits:digits}));return numberFormats.get(key);};
  const fmtNum = (v,digits=0)=>v==null||Number.isNaN(Number(v))?'-':nf(digits).format(Number(v));
  const fmtValue = (v, unit, digits=1) => v == null || Number.isNaN(Number(v)) ? '—' : (/%/.test(String(unit||''))?nf(1,true):nf(digits)).format(Number(v));
  const fmtPercent = v => fmtValue(v,'%')+'%';
  const csvCell = (value) => { const text=String(value??'');const safe=/^[=+\-@]/.test(text.trimStart())?`'${text}`:text;return `"${safe.replaceAll('"','""')}"`; };
  const labelType = (v) => ({ norma:'Norma', dictamen:'Dictamen de Contraloría', proyecto:'Proyecto legislativo', votacion:'Votación legislativa', indicacion:'Indicación legislativa', informe_legislativo:'Documento legislativo', noticia:'Noticia / comunicado', evento:'Agenda', consulta:'Consulta pública', estadistica:'Estadística', licitacion:'Licitación' }[v] || 'Documento');
  let records = [], sources = [], sourceCatalog = [], taxonomy = { categories:[], industry_presets:[] }, status = {};
  let statistics = { indicators:[], territories:{regions:[],communes:[]} }, purchases = [], events = [];
  let regulatoryLibrary={items:[]}, cyberObligations={items:[]}, oivRegistry={items:[]}, regulatoryCalendar={items:[]};
  let radarPage=1,radarMode='cards'; const PAGE_SIZE=25;
  let selectedCategory = '', selectedIndustry = '', chart = null, map = null, mapLayer = null;

  // Resolve from the app script, not the current page or its base element.
  const appScript=document.currentScript;
  const appRoot=appScript?.src?new URL('../',appScript.src):new URL('./',document.baseURI);
  // Share in-flight and completed requests within this page only. A reload always checks the published snapshot.
  const snapshotRequests=new Map();
  const packedPaths=new Set(['records','search-index','statistics','sector-intelligence','oiv-register','digital-inclusion'].map(n=>'data/'+n+'.json'));
  async function readSnapshot(path,key){
    if(packedPaths.has(path)&&typeof DecompressionStream==='function'){
      try{const packed=new URL(key);packed.pathname+='.gz';const r=await fetch(packed,{cache:'no-store'});if(r.ok&&r.body)return await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).json();}catch{/* fall back to canonical bytes */}
    }
    const r=await fetch(key,{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);return r.json();
  }
  window.TechScopeReadJSON=path=>{
    const key=new URL(path,appRoot).href;
    if(!snapshotRequests.has(key))snapshotRequests.set(key,readSnapshot(path,key).catch(err=>{snapshotRequests.delete(key);throw err}));
    return snapshotRequests.get(key);
  };
  async function getJSON(path,fallback){try{return await window.TechScopeReadJSON(path)}catch{return fallback}}
  const optionalAssets=new Map();
  function loadOptionalAsset(key,src,stylesheet=false) {
    if(optionalAssets.has(key))return optionalAssets.get(key);
    const promise=new Promise(resolve=>{
      const el=document.createElement(stylesheet?'link':'script');
      if(stylesheet){el.rel='stylesheet';el.href=src;}else{el.src=src;el.async=true;}
      el.onload=()=>resolve(true);el.onerror=()=>resolve(false);
      document.head.appendChild(el);
    });
    optionalAssets.set(key,promise);
    return promise;
  }
  const seriesDeepLink=new URLSearchParams(location.search).has('indicator');
  let seriesObserver=null,seriesChartRequested=false;
  function ensureSeriesChart(){
    if(window.Chart){if(!chart&&$('indicator-select')?.value)drawChart($('indicator-select').value);return;}if(seriesChartRequested)return;
    seriesChartRequested=true;seriesObserver?.disconnect();
    loadChartAsset().then(ok=>{if(ok&&!$('estadisticas')?.hidden&&$('indicator-select')?.value)drawChart($('indicator-select').value);});
  }
  function observeSeries(){
    if(window.Chart){ensureSeriesChart();return;}if(seriesChartRequested)return;
    if(seriesDeepLink||!('IntersectionObserver' in window)){ensureSeriesChart();return;}
    const target=$('statistics-chart')?.closest('.chart-frame');if(!target||seriesObserver)return;
    seriesObserver=new IntersectionObserver(entries=>{if(entries.some(x=>x.isIntersecting))ensureSeriesChart();},{rootMargin:'100px'});seriesObserver.observe(target);
  }
  function loadChartAsset(){
    return window.Chart?Promise.resolve(true):loadOptionalAsset('chart','assets/vendor/chartjs/chart.umd.min.js');
  }
  let inclusionRequest=null,atlasRequest=null,atlasObserver=null;
  function loadInclusion(){
    if(!inclusionRequest&&window.TechScopeInclusion)inclusionRequest=loadChartAsset().then(()=>window.TechScopeInclusion.init());
    return inclusionRequest||Promise.resolve();
  }
  function ensureAtlas(){
    if(atlasRequest)return atlasRequest;
    atlasObserver?.disconnect();
    $('atlas-meta').textContent='Cargando cartografia';
    if(!mapDataRequest)mapDataRequest=loadMapData().then(g=>{window.territoryGeo=g;});
    atlasRequest=Promise.all([mapDataRequest,loadOptionalAsset('leaflet','assets/vendor/leaflet/leaflet.js'),loadOptionalAsset('leaflet-css','assets/vendor/leaflet/leaflet.css',true),loadInclusion()]).then(()=>{
      if($('atlas').hidden)return;
      renderMap();requestAnimationFrame(()=>map?.invalidateSize());
    });
    return atlasRequest;
  }
  function observeAtlas(){
    if(atlasRequest||atlasObserver)return;
    if(!('IntersectionObserver' in window)){ensureAtlas();return;}
    atlasObserver=new IntersectionObserver(entries=>{if(entries.some(x=>x.isIntersecting))ensureAtlas();},{rootMargin:'160px'});
    for(const id of ['atlas','comparacion-comunal','velocidades-historicas'])atlasObserver.observe($(id));
  }
  function updateURL() {
    const p = new URLSearchParams(location.search);
    const fields = {q:'search',category:'category',industry:'industry',org:'record-org',from:'date-from',to:'date-to',type:'record-type'};
    for (const [key,id] of Object.entries(fields)) {
      const field = $(id);
      if (!field) continue;
      const value = String(field.value || '').trim();
      value ? p.set(key,value) : p.delete(key);
    }
    history.replaceState(null,'',`${location.pathname}${p.size ? `?${p}` : ''}${location.hash}`);
  }
  const chileDateTime=v=>v?new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(v)):'—';
  const chileDay=v=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(v));
  let featuredIds=new Set(),deadlineData=[],pipelineData=[],mapDataRequest=null;
  function setStatus() {
    const link=$('header-update');if(!link)return;
    const state=status.overall==='active'?'activa':status.overall==='manual'?'manual':'parcial';
    link.setAttribute('aria-label','Estado de cobertura '+state+'. Abrir fuentes y metodología.');
    link.title='Abrir fuentes y metodología';
  }
  function decodeTopology(t){
    if(t?.type!=='Topology'||!Array.isArray(t.arcs))throw new Error('Invalid topology');
    const transform=t.transform;
    const arcs=t.arcs.map(arc=>{let x=0,y=0;return arc.map(point=>{if(!transform)return point.slice();x+=point[0];y+=point[1];return [x*transform.scale[0]+transform.translate[0],y*transform.scale[1]+transform.translate[1]];});});
    const ring=ids=>{const result=[];for(const id of ids){const arc=id<0?arcs[~id].slice().reverse():arcs[id];result.push(...(result.length?arc.slice(1):arc));}if(result.length&&(result[0][0]!==result.at(-1)[0]||result[0][1]!==result.at(-1)[1]))result.push(result[0].slice());return result;};
    const geometry=g=>({type:g.type,coordinates:g.type==='Polygon'?g.arcs.map(ring):g.arcs.map(p=>p.map(ring))});
    const features=Object.values(t.objects||{}).flatMap(o=>o.geometries||[]).map(g=>({type:'Feature',properties:g.properties||{},geometry:geometry(g)}));
    if(!features.length)throw new Error('Empty topology');
    return {type:'FeatureCollection',features,metadata:t.metadata||{}};
  }
  async function loadMapData(){
    const t=await getJSON('data/territories.topojson',null);
    try{return decodeTopology(t);}catch{return getJSON('data/territories.geojson',{type:'FeatureCollection',features:[]});}
  }
  let purchaseRequest=null,catalogRequest=null,purchasesReady=false;
  function ensurePurchases(){
    if(!purchaseRequest)purchaseRequest=getJSON('data/purchases.json',null).then(data=>{
      if(!data){purchaseRequest=null;$('purchases-meta').textContent='No fue posible consultar las compras públicas.';return false}
      purchases=data.items||[];purchasesReady=true;const select=$('purchase-status');
      if(select){const previous=select.value;select.replaceChildren(new Option('Todos los estados',''));
        for(const v of [...new Set(purchases.map(x=>x.status).filter(Boolean))].sort())select.append(new Option(v,v));
        select.value=previous;}
      renderPurchases();if(searchTerm())renderGlobalSearch();return true;
    });return purchaseRequest;
  }
  function ensureCatalog(){
    if(!catalogRequest)catalogRequest=getJSON('data/source-catalog.json',null).then(data=>{
      if(!data){catalogRequest=null;return false}sourceCatalog=data.items||[];renderSourceCatalog();return true;
    });return catalogRequest;
  }
  function route(){
    const rawHash=location.hash.slice(1); if(rawHash.startsWith('doc=')){showDocument(decodeURIComponent(rawHash.slice(4)));return;} if($('doc-drawer').open)$('doc-drawer').close();
    const hash=rawHash, aliases={main:'resumen',destacados:'resumen',novedades:'radar',agenda:'radar',estadisticas:'datos',atlas:'datos',cobertura:'fuentes'};
    const key=aliases[hash]||hash||document.body.dataset.defaultView||'resumen', view=['resumen','radar','datos','licitaciones','reportes','fuentes','buscar'].includes(key)?key:'resumen';
    document.querySelectorAll('[data-view]').forEach(el=>el.hidden=el.dataset.view!==view);
    document.querySelectorAll('[data-nav]').forEach(el=>{const active=el.dataset.nav===view;el.classList.toggle('active',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');});
    if(view==='buscar') renderGlobalSearch();
    if(view==='licitaciones'){ensurePurchases();}
    if(view==='fuentes'){ensureCatalog();}
    if(view==='datos') {
      renderTerritoryTable();
      observeSeries();
      observeAtlas();if(hash==='atlas')ensureAtlas();
    }
    if(hash==='atlas'||hash==='agenda'||hash==='cobertura')requestAnimationFrame(()=>$(hash)?.scrollIntoView());else if(hash!=='main')window.scrollTo(0,0);
  }
  let radarScope='official', mediaFilter='';
  function mediaGroup(r){const id=r.source_id||'';if(id.startsWith('guild-'))return 'guild';if(id==='pisapapeles-rss'||id.startsWith('press-special-'))return 'special';if(id.startsWith('press-'))return 'general';return '';}
  function isMedia(r){return !!mediaGroup(r);}
  function sourceKind(r){
    const id=r.source_id||'';
    if(isMedia(r))return 'media';
    if(id==='diario-oficial'||id==='bcn-leychile'||r.record_type==='norma')return 'norm';
    if(id==='fne-rss')return 'competition';
    if(id.includes('camara')||id.includes('senado')||r.record_type==='proyecto')return 'legislative';
    return 'sector';
  }
  function sourceLabel(r){if(isMedia(r))return {general:'Prensa económica y política',special:'Especializada TIC y Telco',guild:'Gremios y sociedad civil'}[mediaGroup(r)];return {media:'Prensa y mercado',norm:'Normativa',competition:'Competencia',legislative:'Congreso',sector:'Organismo sectorial'}[sourceKind(r)];}
  function renderHomeCoverage(){
    const mediaList=$('home-media-list'), techList=$('home-tech-list'), label=$('home-media-status');
    if(!mediaList||!techList||!label)return;
    const chronological=(a,b)=>String(b.published_at||'').localeCompare(String(a.published_at||''));
    const valid=r=>/^https?:\/\//i.test(r.url||'');
    const card=r=>'<article class="weekly-card"><div class="weekly-meta">'+esc(r.organization||sourceLabel(r))+' · '+fmtDate(r.published_at)+'</div><a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">'+esc(editorialTitle(r.title))+'</a><p>'+esc((r.summary||'').slice(0,180))+'</p></article>';
    const media=records.filter(r=>isMedia(r)&&valid(r)&&r.published_at).sort(chronological).slice(0,6);
    label.textContent=media.length?'Últimas publicaciones indexadas, diferenciadas de la normativa oficial.':'Sin noticias sectoriales indexadas en el snapshot disponible; los nuevos conectores aún no registran publicaciones.';
    mediaList.innerHTML=media.map(card).join('');
    const technical=records.filter(r=>!isMedia(r)&&valid(r)&&/alcance reducido|multibanda|homologaci[oó]n de equipos|certificaci[oó]n de equipos|servicios? limitados? de telecomunicaciones|protocolo.*certificaci[oó]n/i.test(r.title||'')).sort(chronological).slice(0,4);
    if(technical.length)techList.innerHTML=technical.map(card).join('');
  }
  function renderExecutive(){
    if(!$('executive-metrics')||!$('radar-preview'))return;
    const limit=Date.now()-7*86400000, now=Date.now();
    const official=records.filter(r=>!isMedia(r)&&r.record_type!=='evento');
    const recent=official.filter(r=>r.published_at&&Date.parse(r.published_at)>=limit&&Date.parse(r.published_at)<=now);
    const rows=status.sources||[];
    const cut=status.generated_at?new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(status.generated_at)):'—';
    const cards=[['Últimos 7 días',fmtNum(recent.length),'Publicaciones institucionales con fecha'],['Actos y normas',fmtNum(official.filter(r=>r.record_type==='norma').length),'Normas registradas en el archivo'],['Fuentes monitoreadas',fmtNum(rows.length),rows.filter(r=>r.status==='ok').length+' con captura correcta'],['Último corte',cut,status.generated_at?new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(status.generated_at))+' · hora Chile':'Sin fecha disponible']];
    $('executive-metrics').innerHTML=cards.map(([label,value,note])=>'<div class="executive-metric"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong><small>'+esc(note)+'</small></div>').join('');
    const items=official.filter(r=>r.published_at&&!featuredIds.has(r.id)).sort((a,b)=>String(b.published_at).localeCompare(String(a.published_at))).slice(0,3);
    $('radar-preview').innerHTML=items.length?items.map(r=>'<article class="weekly-card source-'+sourceKind(r)+'"><div class="weekly-meta"><span class="source-badge">'+sourceLabel(r)+'</span> '+fmtDate(r.published_at)+' · '+esc(r.organization||'')+'</div><a href="'+esc(r.detail_url||r.url)+'">'+esc(editorialTitle(r.title))+'</a></article>').join(''):'<p class="empty-state">No hay documentos institucionales disponibles.</p>';
  }
  function renderDeadlines(){
    const openList=$('open-deadlines'),closedList=$('closed-deadlines');
    if(!openList&&!closedList)return;
    const today=chileDay(new Date()),day=Date.parse(today+'T00:00:00Z');
    const rows=deadlineData.map(r=>({...r,remaining:Math.round((Date.parse(r.closing_date+'T00:00:00Z')-day)/86400000)})).filter(r=>Number.isFinite(r.remaining));
    const html=r=>'<article class="deadline-card"><span class="source-badge">'+esc(r.organization)+'</span><strong>'+esc(editorialTitle(r.title))+'</strong><span class="deadline-date">'+esc(fmtDate(r.closing_date))+' · '+esc(r.date_basis==='calculated'?'Fecha calculada':r.kind)+'</span><span class="deadline-count '+(r.remaining<3?'urgent':r.remaining<10?'soon':'')+'">'+(r.remaining<0?'Vencido':r.remaining===0?'Cierra hoy':r.remaining+' días restantes')+'</span><small>'+esc(r.evidence||'')+'</small><a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">Ir a la convocatoria ↗</a></article>';
    const upcoming=rows.filter(r=>r.remaining>=0).sort((a,b)=>a.remaining-b.remaining),past=rows.filter(r=>r.remaining<0).sort((a,b)=>b.remaining-a.remaining);
    if(openList)openList.innerHTML=upcoming.length?upcoming.map(html).join(''):'<p class="empty-state">No hay plazos abiertos confirmados en las fuentes consultadas.</p>';
    if(closedList)closedList.innerHTML=past.length?past.map(html).join(''):'<p>Sin plazos históricos disponibles.</p>';
  }
  function renderPipeline(){
    const target=$('pipeline-list');if(!target)return;
    const stages=['Ingreso','Primer trámite','Segundo trámite','Publicado / vigente'];
    target.innerHTML=pipelineData.length?pipelineData.map(r=>'<article class="pipeline-card"><div class="pipeline-title"><span class="mono">'+esc(r.bulletin)+'</span><strong>'+esc(editorialTitle(r.title))+'</strong></div><div class="pipeline-steps">'+stages.map((stage,i)=>'<span class="'+(i<r.stage?'done':'')+'">'+esc(stage)+'</span>').join('')+'</div><p class="data-note">'+esc(r.date_label)+' · '+esc(fmtDate(r.date))+' · '+esc(r.organization||'')+'</p><a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">Expediente oficial ↗</a><span class="data-note">Etapa posterior no confirmada</span></article>').join(''):'<p class="empty-state">Sin hitos documentados en el último corte.</p>';
  }
  let drawerReturnHash='',drawerTrigger=null,drawerRecord=null;
  function showDocument(id){
    const r=records.find(x=>x.id===id);if(!r)return;
    drawerRecord=r;const dialog=$('doc-drawer');
    const title=editorialTitle(r.title||'Documento'),org=r.organization||'Fuente institucional',summary=r.summary||'Consulta el documento original.';
    const amounts=String(title+' '+summary).match(/(?:US\$|USD|CLP|\$)\s*[\d.,]+(?:\s*millones)?/gi)||[];
    const matter=(r.category_ids||[]).map(id=>(taxonomy.categories||[]).find(x=>x.id===id)?.name||id).join(', ');
    const industries=(taxonomy.industry_presets||[]).filter(i=>(i.categories||[]).some(id=>(r.category_ids||[]).includes(id))).map(i=>i.name||i.label||i.id).join(', ');
    const fields=[['Materia',matter||'No clasificada'],['Industria',industries||'No clasificada'],['Boletín / ID',r.bulletin||r.procurement_code||r.cve||'No informado'],['Monto mencionado',amounts.length?[...new Set(amounts)].slice(0,3).join(' · ')+' (extracto, verificar fuente)':'No informado'],['Estado editorial',r.editorial_status==='reviewed'?'Revisión editorial':r.editorial_status==='source_validated'?'Detectada automáticamente':'Pendiente de revisión editorial']];
    $('drawer-body').innerHTML='<div class="drawer-meta"><span class="source-badge">'+esc(org)+'</span><span>'+esc(labelType(r.record_type))+' · '+esc(r.published_at?fmtDate(r.published_at):'Sin fecha de publicación')+'</span></div><h2 id="drawer-title">'+esc(title)+'</h2><p>'+esc(summary)+'</p><dl class="drawer-fields">'+fields.map(([k,v])=>'<div><dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd></div>').join('')+'</dl>'+(r.attachments?.length?'<h3>Documentos asociados</h3><ul>'+r.attachments.map(a=>'<li><a href="'+esc(a.url)+'" target="_blank" rel="noopener noreferrer">'+esc(a.title)+'</a></li>').join('')+'</ul>':'')+'<p><a href="'+esc(r.detail_url||r.url)+'">Ficha permanente ↗</a></p>';
    $('drawer-source').href=r.url;$('drawer-feedback').textContent='';if(!dialog.open){dialog.showModal();$('drawer-close').focus();}
  }
  function openDocument(id,trigger){
    if(!location.hash.startsWith('#doc='))drawerReturnHash=location.hash;
    drawerTrigger=trigger;location.hash='doc='+encodeURIComponent(id);showDocument(id);
  }
  function closeDocument(){
    const dialog=$('doc-drawer');
    if(location.hash.startsWith('#doc='))history.replaceState(null,'',location.pathname+location.search+(drawerReturnHash||''));
    if(dialog.open)dialog.close();
    drawerTrigger?.focus();
  }
  function setupDrawer(){
    const dialog=$('doc-drawer');if(!dialog)return;$('drawer-close').onclick=closeDocument;
    dialog.addEventListener('cancel',e=>{e.preventDefault();closeDocument();});
    dialog.addEventListener('close',()=>{if(dialog.open)return;drawerTrigger?.focus();});
    dialog.addEventListener('click',e=>{if(e.target===dialog){const rect=dialog.getBoundingClientRect();if(e.clientX<rect.left)closeDocument();}});
    $('drawer-copy').onclick=async()=>{const r=drawerRecord;if(!r)return;const date=r.published_at?new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',year:'numeric',month:'long',day:'numeric'}).format(new Date(r.published_at)):'s. f.';const citation=(r.organization||'Fuente institucional')+'. ('+date+'). '+r.title+'. '+r.url;try{await navigator.clipboard.writeText(citation);$('drawer-feedback').textContent='Cita copiada.';}catch{const field=document.createElement('textarea');field.value=citation;$('drawer-feedback').replaceChildren(field);field.select();}};
    const recordList=$('record-list');
    if(recordList)recordList.addEventListener('click',e=>{const link=e.target.closest('[data-doc]');if(!link||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();openDocument(link.dataset.doc,link);});
  }
  let legalSearchPromise=null, legalSearchReady=false,legalSearchFailed=false;
  function canonicalOrg(value){
    const raw=String(value||'').trim();const key=normalize(raw).replace(/\s+/g,' ');
    if(/^(agencia nacional de ciberseguridad|anci)(?:\s*(?:[·|–-]\s*)?noticias)?$/.test(key))return 'Agencia Nacional de Ciberseguridad';
    if(/^(subtel|subsecretaria de telecomunicaciones(?: de chile)?)(?:\s*(?:[·|–-]\s*)?noticias)?$/.test(key))return 'Subsecretaría de Telecomunicaciones';
    return raw;
  }
  let searchCategory='',searchShown=25;
  function renderGlobalSearch(){
    const q=searchTerm(), target=$('global-results');if(!target)return;
    if(!q){target.innerHTML='<p class="empty-state">Escribe una ley, resolución, obligación, entidad, materia o palabra clave.</p>';return;}
    if(!legalSearchReady&&!legalSearchPromise&&!legalSearchFailed){legalSearchPromise=Promise.all(['data/regulatory-library.json','data/cyber-obligations.json','data/oiv-register.json','data/regulatory-calendar.json'].map(x=>getJSON(x,null))).then(([lib,obl,oiv,cal])=>{regulatoryLibrary=lib||{items:[]};cyberObligations=obl||{items:[]};oivRegistry=oiv||{items:[]};regulatoryCalendar=cal||{items:[]};legalSearchReady=!!(lib&&obl&&oiv&&cal);legalSearchFailed=!legalSearchReady;legalSearchPromise=null;if(searchTerm())renderGlobalSearch()});}
    if(!purchasesReady&&!purchaseRequest)ensurePurchases();
    const matches=(items,fields)=>items.filter(r=>normalize(fields.map(f=>Array.isArray(r[f])?r[f].join(' '):(r[f]||'')).join(' ')).includes(q));
    const queryId=q.replace(/^ley\s*/,'').replace(/[^a-z0-9]/g,'');
    const regRows=matches(regulatoryLibrary.items||[],['id','instrument_id','instrument_number','title','authority','sector','status','summary','subjects','related_instruments']).sort((a,b)=>{
      const score=x=>{const ids=[x.instrument_number,x.id].map(value=>normalize(value||'').replace(/[^a-z0-9]/g,''));return ids.some(value=>value===queryId||value.replace(/^ley/,'')===queryId)?2:normalize(x.title||'').includes(q)?1:0;};
      return score(b)-score(a)||String(b.publication_date||'').localeCompare(String(a.publication_date||''));
    }).map(r=>[r.instrument_number+' · '+r.title,'biblioteca/?reg-query='+encodeURIComponent(q)]);
    const obligationRows=matches(cyberObligations.items||[],['obligation','subjects','subject_group','legal_basis','deadline','authority','status','detail','trigger']).map(r=>[r.obligation+' · '+r.legal_basis,'obligaciones/?reg-query='+encodeURIComponent(q)]);
    const oivRows=matches(oivRegistry.items||[],['name','sector','resolution','status']).map(r=>[r.name+' · '+r.sector+' · '+r.resolution,'oiv/?reg-query='+encodeURIComponent(q)]);
    const calendarRows=matches(regulatoryCalendar.items||[],['title','organization','kind','sector','evidence','related_instruments']).map(r=>[r.title+' · '+r.date,'calendario/?reg-query='+encodeURIComponent(q)]);
    const radarRows=[];
    const radarByTitle=new Map(),radarByBulletin=new Map();
    for(const r of matches(records,['title','summary','organization','bulletin','instrument_number','official_identifier']).sort((a,b)=>Number(b.source_id==='diario-oficial')-Number(a.source_id==='diario-oficial'))){
      const type=r.record_type||'documento';
      const titleKey=normalize(r.title||'').replace(/[^a-z0-9]+/g,' ').trim();
      const bulletin=String(r.bulletin||'').replace(/[^0-9]/g,'');
      const typedLaw=normalize(r.instrument_type||'')==='ley';
      const explicitLaw=String(r.official_identifier||'').match(/^ley\s+(\d{2}\.?\d{3})\b/i);
      const titleLaw=titleKey.match(/^ley (?:numero |n o |n )?(\d{2}) (\d{3})\b/);
      const rawLaw=typedLaw?String(r.instrument_number||r.official_identifier||'').match(/^\d{2}\.?\d{3}$/)?.[0]:null;
      const law=type==='norma'?(rawLaw||explicitLaw?.[1]||(titleLaw?titleLaw[1]+titleLaw[2]:null)):null;
      const titleId=law?'ley:'+law.replace(/\D/g,''):[type,titleKey].join('|'),bulletinId=bulletin?[type,bulletin].join('|'):'';
      const existing=(bulletinId&&radarByBulletin.get(bulletinId))||radarByTitle.get(titleId);
      if(existing){
        existing.references+=1;existing.alternates.push([r.title,r.detail_url||r.url,r.source_id==='bcn-leychile'?'BCN · LeyChile':r.source_id==='bcn-open-data'?'BCN · Datos abiertos':r.organization]);
        radarByTitle.set(titleId,existing);
        if(bulletinId)radarByBulletin.set(bulletinId,existing);
      }else{
        const item={title:r.title||'Documento sin título',url:r.detail_url||r.url,references:1,alternates:[]};
        radarRows.push(item);radarByTitle.set(titleId,item);
        if(bulletinId)radarByBulletin.set(bulletinId,item);
      }
    }
    const groups=[
      ['Biblioteca normativa',regRows],
      ['Obligaciones de ciberseguridad',obligationRows],
      ['Operadores de importancia vital',oivRows],
      ['Calendario regulatorio',calendarRows],
      ['Radar documental',radarRows.map(r=>[r.title,r.url,r.references,r.alternates])],
      ['Series estadísticas',matches(statistics.indicators||[],['title','source']).map(r=>[r.title,'datos/?indicator='+encodeURIComponent(r.id)])],
      [purchasesReady?'Compras públicas':'Compras públicas · índice pendiente',matches(purchases,['title','organization','procurement_code']).map(r=>[r.title,r.url])],
      ['Agenda',matches(events,['title','organization']).map(r=>[r.title,r.url])]
    ];
    const resultGroups=groups.filter(([,rows])=>rows.length);
    const displayed=resultGroups.filter(([label])=>!searchCategory||searchCategory===label);
    const total=resultGroups.reduce((sum,[,rows])=>sum+rows.length,0);
    const status=[];
    if(!legalSearchReady)status.push(legalSearchFailed?'Cobertura parcial: uno o más índices legales no pudieron cargarse.':'Consultando índices jurídicos especializados…');
    if(!purchasesReady)status.push('El índice de compras públicas está en carga.');
    const statusHtml=status.length?'<p class="data-note">'+status.map(esc).join(' ')+'</p>':'';
    const summaryHtml=total
      ?'<p class="data-note search-result-summary">'+fmtNum(total)+' resultados agrupados en '+fmtNum(resultGroups.length)+' secciones.</p>'
      :(!legalSearchReady&&!legalSearchFailed
        ?'<p class="data-note">La búsqueda sigue consultando los índices jurídicos disponibles.</p>'
        :'<div class="empty-state"><strong>No hay resultados para “'+esc($('search').value.trim())+'”.</strong><p>Prueba con otra materia o busca el número oficial con y sin puntos o guiones.</p></div>');
    const groupsHtml=displayed.map(([label,rows])=>'<section class="search-group"><h3>'+label+' · '+rows.length+'</h3>'+rows.slice(0,searchShown).map(([title,url,references=1,alternates=[]])=>'<div class="search-result-item"><p><a href="'+esc(url)+'">'+esc(title)+'</a></p>'+(references>1?'<details class="search-reference-note"><summary>'+fmtNum(references)+' versiones documentales</summary>'+alternates.map(([t,u,o])=>'<p><a href="'+esc(u)+'">'+esc(o||t)+'</a></p>').join('')+'</details>':'')+'</div>').join('')+'</section>').join('');
    target.innerHTML=statusHtml+summaryHtml;
    if(resultGroups.length){const tools=document.createElement('div');tools.className='ds-search-facets';tools.setAttribute('role','group');tools.setAttribute('aria-label','Filtrar resultados por tipo');for(const [label,n] of [['',total],...resultGroups.map(([label,rows])=>[label,rows.length])]){const b=document.createElement('button');b.type='button';b.className='quiet-button';b.textContent=(label||'Todos')+' · '+n;b.setAttribute('aria-pressed',String(searchCategory===label));b.onclick=()=>{searchCategory=label;searchShown=25;renderGlobalSearch();};tools.append(b)}target.append(tools);}
    target.insertAdjacentHTML('beforeend',groupsHtml);
    if(displayed.some(([,rows])=>rows.length>searchShown)){const more=document.createElement('button');more.type='button';more.className='quiet-button';more.textContent='Mostrar más resultados por categoría';more.onclick=()=>{searchShown+=25;renderGlobalSearch();};target.append(more);}

  }
  function renderChips(){
    const target=$('active-filters');target.replaceChildren();
    for(const id of ['search','category','industry','record-type','date-from','date-to']){
      const el=$(id);if(!el.value)continue;
      const b=document.createElement('button');b.type='button';b.className='filter-chip';
      const value=el.tagName==='SELECT'?el.selectedOptions[0]?.textContent:el.value;
      b.textContent=value+' ×';b.setAttribute('aria-label','Quitar filtro '+value);
      b.onclick=()=>{el.value='';el.dispatchEvent(new Event(el.tagName==='INPUT'&&id==='search'?'input':'change'));};target.appendChild(b);
    }
  }
  function renderTopics() {
    const list = $('topic-list'), select = $('category'), industry = $('industry');
    if(!list||!select||!industry)return;
    list.replaceChildren();
    for (const c of (taxonomy.categories || [])) {
      const name = c.name || c.id, tags = (c.tags || []).slice(0, 3).join(' · ');
      const b = document.createElement('button'); b.type = 'button'; b.className = 'topic-button'; b.dataset.category = c.id;
      b.innerHTML = `<strong>${esc(name)}</strong><small>${esc(tags)}</small>`;
      b.addEventListener('click', () => { selectedCategory = selectedCategory === c.id ? '' : c.id; select.value = selectedCategory; updateTopics(); renderRecords(); updateURL(); location.hash='radar'; });
      list.appendChild(b);
      const opt = document.createElement('option'); opt.value = c.id; opt.textContent = name; select.appendChild(opt);
    }
    for (const item of taxonomy.industry_presets || []) {
      const opt = document.createElement('option'); opt.value = item.key || item.url_key || normalize(item.name).replace(/\s+/g,'-'); opt.textContent = item.name; industry.appendChild(opt);
    }
    updateTopics();
  }
  function updateTopics() { document.querySelectorAll('.topic-button').forEach(b=>{const active=b.dataset.category===selectedCategory;b.classList.toggle('selected',active);b.setAttribute('aria-pressed',String(active));}); }
  function currentIndustry() { const select=$('industry');return select?(taxonomy.industry_presets || []).find(x => (x.key || x.url_key) === select.value):undefined; }
  function searchTerm() { return normalize($('search').value.trim()); }
  function matchingRecords() {
    const q = searchTerm(), cat = $('category').value, type = $('record-type').value;
    const industry = currentIndustry(), industryCats = (industry?.categories || []).filter(x => String(x).startsWith('c'));
    const from = $('date-from').value, to = $('date-to').value, organization=$('record-org')?.value||'';
    return records.filter(r => {
      const hay = normalize([r.title,r.summary,r.organization,(r.tags||[]).join(' '),r.bulletin,r.cve,r.procurement_code].join(' '));
      const date = (r.published_at || r.document_date || '').slice(0,10);
      return (radarScope==='media'?(isMedia(r)&&(!mediaFilter||mediaGroup(r)===mediaFilter)):!isMedia(r)) && (!organization || canonicalOrg(r.organization)===canonicalOrg(organization)) && (!q || hay.includes(q)) && (!cat || (r.category_ids||[]).includes(cat)) && (!industryCats.length || (r.category_ids||[]).some(c => industryCats.includes(c))) && r.record_type !== 'evento' && (!type || r.record_type === type) && (!from || (date && date >= from)) && (!to || (date && date <= to));
    }).sort((a,b) => String(b.published_at || b.document_date || '').localeCompare(String(a.published_at || a.document_date || '')));
  }
  // Group only matching legislative projects, never individual alerts, sessions or laws.
  function groupLegislative(rows){
    const groups=new Map(),out=[];
    for(const r of rows){
      const bulletin=String(r.bulletin||'').replace(/[.\s]/g,'');
      const key=r.record_type==='proyecto'&&/^\d+-\d+$/.test(bulletin)&&['camara-open-data','senado-tramitacion'].includes(r.source_id)?bulletin+'|'+normalize(r.title||'').replace(/[^a-z0-9]+/g,' ').trim():null;
      if(!key){out.push(r);continue}
      const entry=groups.get(key);
      if(!entry){const copy={...r,relatedRecords:[]};groups.set(key,copy);out.push(copy)}
      else if(entry.source_id!==r.source_id&&!entry.relatedRecords.some(x=>x.source_id===r.source_id)){entry.relatedRecords.push(r)}
      else out.push(r);
    }
    return out;
  }
  function renderRecords() {
    if(!$('record-list'))return;
    if(!$('ds-radar-mode')){const control=document.createElement('label');control.className='ds-radar-mode';control.innerHTML='Presentación <select id="ds-radar-mode"><option value="cards">Fichas</option><option value="table">Tabla compacta</option></select>';const sort=$('radar-sort');sort.closest('label').after(control);const mode=$('ds-radar-mode');mode.value=radarMode;mode.onchange=()=>{radarMode=mode.value;renderRecords()};}
    const rawMatches = matchingRecords(); const matches=groupLegislative(rawMatches); renderChips();
    const sort=$('radar-sort').value;
    if(sort==='oldest')matches.sort((a,b)=>String(a.published_at||a.document_date||'9999').localeCompare(String(b.published_at||b.document_date||'9999')));
    if(sort==='title')matches.sort((a,b)=>String(a.title).localeCompare(String(b.title),'es'));
    const pages=Math.max(1,Math.ceil(matches.length/PAGE_SIZE));radarPage=Math.min(radarPage,pages);
    const start=(radarPage-1)*PAGE_SIZE, visible=matches.slice(start,start+PAGE_SIZE);
    const pager=$('radar-pagination');pager.replaceChildren();
    for(const [label,delta,disabled] of [['Anterior',-1,radarPage===1],['Siguiente',1,radarPage===pages]]){const b=document.createElement('button');b.className='quiet-button';b.textContent=label;b.disabled=disabled;b.onclick=()=>{radarPage+=delta;renderRecords();$('result-count').scrollIntoView({block:'start'});};pager.appendChild(b);}
    const pageLabel=document.createElement('span');pageLabel.textContent='Página '+radarPage+' de '+pages;pager.insertBefore(pageLabel,pager.lastChild);
    pager.hidden=pages===1;
    $('result-count').textContent = 'Mostrando '+(matches.length?start+1:0)+'–'+(start+visible.length)+' de '+fmtNum(matches.length)+' resultados · '+fmtNum(rawMatches.length)+' documentos coincidentes · '+fmtNum(records.length)+' documentos indexados.';
    const list = $('record-list'); list.replaceChildren();
    if (!matches.length) {
      const p = document.createElement('p'); p.className='empty-state';
      p.textContent = records.length ? 'No hay registros que coincidan con estos filtros.' : 'No hay registros disponibles para esta consulta.';
      list.appendChild(p); return;
    }
    if(radarMode==='table'){
      const wrap=document.createElement('div');wrap.className='table-scroll ds-radar-table';wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Resultados regulatorios en tabla');
      const rows=visible.map(r=>'<tr><td>'+esc(r.published_at?fmtDate(r.published_at):r.document_date?'Emisión: '+r.document_date:'Sin publicación declarada')+'</td><td><a data-doc="'+esc(r.id)+'" href="'+esc(r.detail_url||r.url)+'">'+esc(editorialTitle(r.title))+'</a>'+(r.relatedRecords?.length?'<small>Referencias relacionadas: '+r.relatedRecords.length+'</small>':'')+'</td><td>'+esc(r.organization||'No identificado')+'</td><td>'+esc(sourceLabel(r))+'</td><td>'+esc(r.status||'No informado')+'</td><td>'+esc(r.editorial_status==='reviewed'?'Revisión editorial':r.editorial_status==='pending_review'?'Pendiente de revisión':'No informado')+'</td><td><a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">Original</a></td></tr>').join('');
      wrap.innerHTML='<table class="data-table"><caption>Resultados regulatorios de esta página. El CSV conserva todos los documentos coincidentes.</caption><thead><tr>'+['Fecha','Documento','Organismo','Tipo','Estado','Revisión','Fuente'].map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+rows+'</tbody></table>';list.append(wrap);return;
    }
    for (const r of visible) {
      const card = document.createElement('article'); card.className='record-card source-'+sourceKind(r);
      const tags = (r.tags||[]).slice(0,4).map(t=>`<span class="tag">${esc(t)}</span>`).join('');
      card.innerHTML = `<div class="record-date">${r.published_at?fmtDate(r.published_at):r.document_date?'Emisión: '+esc(r.document_date):'Sin fecha de publicación · detectado '+fmtDate(r.first_seen_at)}</div><div><span class="source-badge">${esc(sourceLabel(r))}</span><h2 class="record-title"><a data-doc="${esc(r.id)}" href="${esc(r.detail_url||r.url)}">${esc(editorialTitle(r.title))}</a></h2><p class="record-summary">${esc(r.summary || 'Sin descripción breve en la fuente.')}</p><div class="record-meta"><span>${esc(r.organization || 'Organismo no identificado')}</span>${r.bulletin ? `<span>Boletín ${esc(r.bulletin)}</span>`:''}${r.status ? `<span class="semantic-status">${esc(r.status)}</span>`:''}${r.event_date ? `<span>Sesión ${fmtDate(r.event_date)}${r.start_time ? ` · ${esc(r.start_time)}` : ''}</span>`:''}${tags}${r.editorial_status==='reviewed'?'<span class="editorial-badge">Destacado editorial</span>':''}</div></div><a class="record-source" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">Fuente original ↗</a>`;
      if(r.relatedRecords?.length){const more=document.createElement('details');more.className='related-legislative';const heading=document.createElement('summary');heading.textContent='Otras referencias del mismo proyecto ('+r.relatedRecords.length+')';more.append(heading);for(const ref of r.relatedRecords){const line=document.createElement('p');const link=document.createElement('a');link.href=ref.detail_url||ref.url;link.textContent=ref.organization||ref.source_id;line.append(link,document.createTextNode(ref.stage?' · '+ref.stage:''));more.append(line)}card.querySelector('.record-meta').after(more);}
      list.appendChild(card);
    }
  }
  function downloadFilteredRecords() {
    const fields=['id','published_at','document_date','date_basis','record_type','title','organization','instrument_number','bulletin','status','summary','url'];
    const rows=[fields,...matchingRecords().map(r=>fields.map(field=>r[field]??''))];
    const csv=rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
    const link=document.createElement('a');link.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));link.download=`techscope-seleccion-${new Date().toISOString().slice(0,10)}.csv`;link.click();URL.revokeObjectURL(link.href);
  }
  function renderSources() {
    const target=$('source-list');if(!target)return;target.replaceChildren();
    const rows=status.sources||[];
    if(!rows.length){target.innerHTML='<p class="empty-state">No hay cobertura confirmada en el corte disponible.</p>';return;}
    for(const s of rows){
      const row=document.createElement('div');row.className='source-row';
      const label=s.status==='active'?'Activa':s.status==='manual'?'Manual':'Parcial';
      const stateClass=s.status==='active'?'ok':s.status==='manual'?'manual':'partial';
      const last=s.last_success_at?'Última actualización: '+fmtDate(s.last_success_at):'Sin actualización registrada';
      const sourceLink=/^https?:\/\//i.test(s.url||'')&&!s.url.includes('{')?'<a href="'+esc(s.url)+'" target="_blank" rel="noopener noreferrer">Fuente original ↗</a>':'';
      row.innerHTML='<span class="source-dot '+stateClass+'"></span><span>'+esc(s.name||'Fuente pública')+'<small>'+esc(last)+'</small><small>'+sourceLink+'</small></span><span class="source-status">'+label+'</span>';
      target.appendChild(row);
    }
  }

  function renderSourceCatalog() {
    if(!sourceCatalog.length)return;
    const search=$('source-catalog-search'),filter=$('source-catalog-class'),target=$('source-catalog-list');
    if(!search||!filter||!target)return;
    const q=normalize(search.value),klass=filter.value;
    const rows=sourceCatalog.filter(s=>(!q||normalize([s.name,s.category].join(' ')).includes(q))&&(!klass||s.integration_status===klass));
    target.innerHTML=rows.length?rows.map(s=>'<tr><td><a href="'+esc(s.url)+'" target="_blank" rel="noopener noreferrer">'+esc(s.name)+' ↗</a><small>'+esc(s.category||'Fuente pública')+'</small></td><td><span class="semantic-status">'+esc(s.integration_status||'Manual')+'</span></td></tr>').join(''):'<tr><td colspan="2">No hay fuentes que coincidan con el filtro.</td></tr>';
  }

  function renderWeekly(weekly) {
    featuredIds=new Set((weekly.items||[]).map(r=>r.id));
    const target = $('weekly-list'); target.replaceChildren();
    if (weekly.generated_at) $('weekly-meta').textContent = `Actualizado ${fmtDate(weekly.generated_at)} · ${weekly.coverage || 'cobertura no declarada'} · ventana de siete días.`;
    if (!weekly.items || !weekly.items.length) {
      const p = document.createElement('p'); p.className='empty-state'; p.textContent = weekly.message || 'Aún no hay novedades semanales registradas.'; target.appendChild(p); return;
    }
    for (const r of weekly.items.slice(0,8)) {
      const card = document.createElement('article'); card.className='weekly-card source-'+sourceKind(records.find(x=>x.id===r.id)||r);
      card.innerHTML = `<div class="weekly-meta">${fmtDate(r.published_at)} · ${esc(r.organization || 'Fuente institucional')}</div><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(editorialTitle(r.title))}</a><p>${esc(r.summary || 'Consulta el documento original para ver el detalle.')}</p>`;
      target.appendChild(card);
    }
  }
  function renderReports(items) {
    const target = $('report-list'); if(!target)return;
    const hasStaticEdition=!!target.querySelector('.report-edition');
    const rssLink=$('rss-link'); if(rssLink)rssLink.hidden=!items.length&&!hasStaticEdition;
    if (!items.length) {
      if(hasStaticEdition)return;
      target.innerHTML='<p class="empty-state">No hay novedades verificadas en este corte. El RSS incluye únicamente cortes diarios con novedades confirmadas.</p>';
      return;
    }
    target.replaceChildren();
    const rows=items.slice().sort((a,b)=>String(b.generated_at).localeCompare(String(a.generated_at)));
    const kinds={daily:'Diario',weekly:'Semanal',monthly:'Mensual'};const cutLabel=v=>fmtDate(v);
    const make=(r,featured=false)=>{const card=document.createElement('article');card.className='report-card report-edition'+(featured?' report-featured':'');
      const links=[['pdf_url','PDF'],['html_url','HTML'],['csv_url','CSV'],['text_url','Texto'],['markdown_url','Markdown']].filter(([k])=>r[k]).map(([k,label])=>'<a class="report-format '+(k==='pdf_url'?'primary':'')+'" href="'+esc(r[k])+'">'+label+'</a>').join('');
      const count=Number(r.item_count||0),coverage=/parcial/i.test(String(r.coverage||''))?'Cobertura parcial':'Cobertura reportada';
      const statusText=r.kind==='daily'&&count===0?'Sin novedades verificadas en las últimas 24 horas':fmtNum(count)+' novedades · '+coverage.toLowerCase();
      card.innerHTML='<div class="report-edition-meta"><span>'+esc(kinds[r.kind]||r.kind||'Reporte')+'</span><time>'+esc(cutLabel(r.generated_at))+'</time></div><h3>'+esc(r.title||'Reporte regulatorio')+'</h3><p>'+esc(statusText)+'</p><div class="report-links">'+links+'</div>'+(r.text_url?'<button class="copy-report quiet-button" type="button" data-url="'+esc(r.text_url)+'">Copiar texto</button>':'');return card};
    const featuredReports=new Set();const lead=document.createElement('div');lead.className='report-lead';lead.innerHTML='<h2>Últimos reportes publicados</h2>';const leadGrid=document.createElement('div');leadGrid.className='report-lead-grid';for(const k of ['daily','weekly','monthly']){const r=rows.find(x=>x.kind===k);if(r){featuredReports.add(r);leadGrid.append(make(r,true))}}lead.append(leadGrid);target.append(lead);
    const archive=document.createElement('section');archive.className='report-archive';archive.innerHTML='<div class="section-heading"><h2>Archivo de reportes</h2></div><div class="ds-archive-tools"><label>Buscar título <input type="search" id="ds-report-query" placeholder="Título o fecha del reporte"></label><label>Periodicidad <select aria-label="Periodicidad del reporte"><option value="">Todos</option><option value="daily">Diarios</option><option value="weekly">Semanales</option><option value="monthly">Mensuales</option></select></label><label>Mes <input type="month" aria-label="Mes del reporte"></label><button type="button" class="quiet-button" id="ds-report-reset">Limpiar</button></div><p class="report-count" aria-live="polite"></p><div class="report-archive-grid"></div><button type="button" class="quiet-button report-more">Ver más reportes</button>';target.append(archive);
    const select=archive.querySelector('select'),month=archive.querySelector('input[type=month]'),query=archive.querySelector('input[type=search]'),more=archive.querySelector('.report-more');let shown=12;
    const params=new URLSearchParams(location.search);query.value=params.get('report-q')||'';if([...select.options].some(o=>o.value===params.get('report-kind')))select.value=params.get('report-kind');month.value=params.get('report-month')||'';
    const draw=()=>{const active=!!(query.value||select.value||month.value);lead.hidden=active;const matched=rows.filter(r=>(active||!featuredReports.has(r))&&(!select.value||r.kind===select.value)&&(!month.value||String(r.generated_at).slice(0,7)===month.value)&&(!query.value||normalize([r.title,r.generated_at,kinds[r.kind]].join(' ')).includes(normalize(query.value))));archive.querySelector('.report-count').textContent=Math.min(shown,matched.length)+' de '+matched.length+' reportes'+(!active?' adicionales a los destacados':'');archive.querySelector('.report-archive-grid').replaceChildren(...matched.slice(0,shown).map(r=>make(r)));more.hidden=shown>=matched.length};
    const changed=()=>{shown=12;const u=new URL(location.href);for(const [k,v] of [['report-q',query.value],['report-kind',select.value],['report-month',month.value]]){if(v)u.searchParams.set(k,v);else u.searchParams.delete(k)}history.replaceState(history.state,'',u);draw()};query.oninput=select.onchange=month.onchange=changed;archive.querySelector('#ds-report-reset').onclick=()=>{query.value=select.value=month.value='';changed()};more.onclick=()=>{shown+=12;draw()};draw();
    target.onclick=async ev=>{const button=ev.target.closest('.copy-report');if(!button)return;try{const response=await fetch(button.dataset.url);if(!response.ok)throw new Error();await navigator.clipboard.writeText(await response.text());button.textContent='Copiado'}catch{button.textContent='Abre el archivo de texto'}};
  }
  const observationCache=new WeakMap(),periodCollator=new Intl.Collator('en',{numeric:true}),monthFormatter=new Intl.DateTimeFormat('es-CL',{month:'short',year:'numeric',timeZone:'UTC'});
  function validObservations(indicator) {if(!indicator)return [];if(!observationCache.has(indicator))observationCache.set(indicator,(indicator.observations||[]).filter(x=>x.value!=null&&Number.isFinite(Number(x.value))).sort((a,b)=>periodCollator.compare(String(a.period),String(b.period))));return observationCache.get(indicator);}
  function latestIndicator(indicator) { return validObservations(indicator).at(-1); }
  function yearChange(indicator) {
    const points=validObservations(indicator),last=points.at(-1);
    if(!last||!['mensual','trimestral','anual'].includes(indicator?.frequency))return null;
    const period=String(last.period),m=period.match(/^(\d{4})(.*)$/);if(!m)return null;
    const previous=points.find(x=>String(x.period)===String(Number(m[1])-1)+m[2]);if(!previous)return null;
    const current=Number(last.value),base=Number(previous.value);
    return base?100*(current/base-1):null;
  }
  function seriesGroup(item) {
    const source=String(item.source||'');
    if(/subtel/i.test(source))return 'Chile · SUBTEL';
    if(/uit|itu/i.test(source+' '+item.id))return 'Comparación internacional · UIT';
    if(/banco mundial|world bank|world development indicators/i.test(source+' '+item.id))return 'Comparación internacional · Banco Mundial';
    return 'Otras fuentes · '+(source||'no identificada');
  }
  let statisticsLoadState='loading';
  async function loadStatistics(){
    const key='techscope.statistics.last-valid.v1';
    const valid=d=>d&&Array.isArray(d.indicators)&&d.territories&&typeof d.territories==='object';
    try{const data=await window.TechScopeReadJSON('data/statistics.json');if(!valid(data))throw Error('Esquema inválido');statisticsLoadState='live';try{localStorage.setItem(key,JSON.stringify({data,stored_at:new Date().toISOString()}));}catch{}return data;}
    catch{try{const cached=JSON.parse(localStorage.getItem(key));if(valid(cached?.data)){statisticsLoadState='cached';return cached.data;}}catch{}statisticsLoadState='error';return {indicators:[],territories:{regions:[],communes:[]}};}
  }
  function statisticsStatus(){
    const meta=$('statistics-meta');if(!meta)return;
    let status=$('ds-statistics-status');if(!status){status=document.createElement('div');status.id='ds-statistics-status';status.setAttribute('role','status');status.className='ds-data-state';meta.after(status);}
    status.replaceChildren();status.hidden=statisticsLoadState==='live';
    if(statisticsLoadState==='live'){status.hidden=false;status.textContent='Archivo publicado: '+(statistics.generated_at||'fecha de actualización no informada')+'. Los períodos de referencia varían por serie.';return;}
    status.append(document.createTextNode(statisticsLoadState==='cached'?'Sin conexión con la fuente. Se muestra la última copia local válida; puede estar desactualizada. Fecha del archivo: '+(statistics.generated_at||'no informada')+'. ':'Error de carga del archivo estadístico. No es posible determinar si existen series disponibles. '));
    const retry=document.createElement('button');retry.type='button';retry.className='quiet-button';retry.textContent='Reintentar';retry.onclick=()=>location.reload();status.append(retry);
  }
  function explorerCatalog(indicators,select){
    if($('ds-catalog'))return;
    const panel=document.createElement('details');panel.id='ds-catalog';panel.className='ds-catalog';panel.innerHTML='<summary>Catálogo de indicadores <span id="ds-catalog-total"></span></summary><div class="ds-catalog-filter"><label>Buscar indicador<input type="search" id="ds-catalog-q" placeholder="5G, fibra, Internet…"></label><label>Fuente<select id="ds-catalog-source"></select></label><label>Frecuencia<select id="ds-catalog-frequency"></select></label></div><p id="ds-catalog-status" role="status"></p><div id="ds-catalog-results" class="ds-catalog-results"></div>';
    $('estadisticas').querySelector('.stats-layout').before(panel);
    const source=$('ds-catalog-source'),frequency=$('ds-catalog-frequency');
    for(const [el,key] of [[source,'source'],[frequency,'frequency']])el.replaceChildren(new Option('Todas',''),...[...new Set(indicators.map(x=>x[key]).filter(Boolean))].sort().map(x=>new Option(x,x)));
    $('ds-catalog-total').textContent='· '+indicators.length+' series';
    const fold=v=>String(v||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
    const draw=()=>{const q=fold($('ds-catalog-q').value);const matches=indicators.filter(x=>(!source.value||x.source===source.value)&&(!frequency.value||x.frequency===frequency.value)&&fold([x.title,x.id,x.source,x.unit,x.territorial_level].join(' ')).includes(q));
      $('ds-catalog-status').textContent=matches.length+' de '+indicators.length+' indicadores';
      $('ds-catalog-results').replaceChildren(...matches.map(x=>{const b=document.createElement('button');b.type='button';b.className='ds-catalog-item';b.setAttribute('aria-pressed',String(select.value===x.id));const name=document.createElement('strong');name.textContent=x.title;const meta=document.createElement('small');meta.textContent=[x.source,x.frequency,x.unit,x.period_end].filter(Boolean).join(' · ');const value=document.createElement('span');value.textContent=fmtValue(latestIndicator(x)?.value,x.unit,1);b.append(name,meta,value);b.onclick=()=>{select.value=x.id;select.dispatchEvent(new Event('change'));panel.open=false;select.focus();};return b}));};
    for(const el of [$('ds-catalog-q'),source,frequency])el.addEventListener(el.tagName==='INPUT'?'input':'change',draw);
    select.addEventListener('change',draw);panel.addEventListener('toggle',()=>{if(panel.open)draw()});draw();
    const nav=document.createElement('nav');nav.className='ds-data-jump';nav.setAttribute('aria-label','Herramientas de investigación');for(const [href,title] of [['#estadisticas','Series nacionales'],['#atlas','Atlas territorial'],['#comparacion-comunal','Comparador comunal'],['#velocidades-historicas','Velocidades históricas'],['../conectividad/#atlas-integrado','Atlas RNC integrado']]){const a=document.createElement('a');a.href=href;a.textContent=title;nav.append(a)}$('estadisticas').before(nav);
  }
  function renderStatistics() {
    const indicators = (statistics.indicators || []).slice().sort((a,b)=>Number(b.id.startsWith('subtel-'))-Number(a.id.startsWith('subtel-'))), select = $('indicator-select'); select.replaceChildren();
    const grouped=new Map();for(const item of indicators){const key=seriesGroup(item);if(!grouped.has(key))grouped.set(key,[]);grouped.get(key).push(item)}
    for(const [label,items] of grouped){const group=document.createElement('optgroup');group.label=label;for(const item of items){const opt=document.createElement('option');opt.value=item.id;opt.textContent=item.title+(item.unit?' · '+item.unit:'');group.appendChild(opt)}select.appendChild(group)}
    statisticsStatus();
    if(statisticsLoadState==='error'){select.innerHTML='<option>Error de carga</option>';select.disabled=true;$('indicator-note').textContent='No se pudo consultar el archivo. Reintenta la descarga.';$('key-metrics').textContent='Cobertura no determinada.';for(const id of ['download-series','series-svg','series-png'])if($(id))$(id).disabled=true;return;}
    if (!indicators.length) { select.innerHTML='<option value="">Sin series disponibles</option>'; $('indicator-note').textContent='No hay series disponibles para este período.'; $('key-metrics').innerHTML='<p class="empty-state">Sin indicadores publicados.</p>'; return; }
    const requested=new URLSearchParams(location.search).get('indicator'); const current = indicators.find(x=>x.id===requested) || indicators.find(x=>x.id==='subtel-5g-connections') || indicators[0]; select.value=current.id;
    explorerCatalog(indicators,select);
    $('statistics-meta').textContent=`${indicators.length} series · datos con período y fuente identificados`;
    const blocks=[['Chile · SUBTEL',indicators.filter(item=>seriesGroup(item)==='Chile · SUBTEL')],['Comparación internacional · UIT / Banco Mundial',indicators.filter(item=>seriesGroup(item).startsWith('Comparación internacional'))],['Otras fuentes',indicators.filter(item=>seriesGroup(item).startsWith('Otras fuentes'))]];
    const card=item=>{const latest=latestIndicator(item),change=yearChange(item);return '<article class="metric-card"><span>'+esc(item.title)+'</span><strong>'+fmtValue(latest?.value,item.unit,1)+'</strong><small>'+esc(item.unit||'unidad no declarada')+' · '+esc(latest?.period||'sin período')+(change==null?'':' · '+(change>=0?'+':'')+fmtPercent(change)+' a 12 meses')+'</small></article>'};
    $('key-metrics').innerHTML=blocks.filter(([,rows])=>rows.length).map(([label,rows])=>'<section class="stats-source-group"><h3>'+esc(label)+'</h3><div class="metric-rail">'+rows.slice(0,3).map(card).join('')+'</div></section>').join('');
    $('key-metrics').querySelectorAll('.stats-source-group .metric-rail').forEach((rail,i)=>{rail.tabIndex=0;rail.setAttribute('role','region');rail.setAttribute('aria-label','Indicadores: '+(rail.previousElementSibling?.textContent||i+1))});
    select.onchange=()=>{drawChart(select.value);ensureSeriesChart()};
    $('download-series').onclick=()=>downloadSelectedSeries(select.value);
    drawChart(select.value);
    renderRegions();
    $('download-regions').onclick=()=>{const fields=['region','servicio','hogares_si','hogares_total','porcentaje'];const rows=[fields];for(const r of statistics.territories?.regions||[])for(const k of ['fixed','mobile','satellite']){const x=r.services?.[k]||{};rows.push([r.region,k,x.yes,x.total,x.percent]);}const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',rows.map(r=>r.map(csvCell).join(',')).join('\n')],{type:'text/csv;charset=utf-8'}));a.download='censo-2024-regiones.csv';a.click();URL.revokeObjectURL(a.href);};
  }
  let seriesRangeId='',seriesSelection=[],seriesExportSVG=null,seriesMode='line',seriesInitial=true,seriesCompareId=new URLSearchParams(location.search).get('compare')||'';
  function seriesControls(item,all){
    let controls=$('series-controls');
    if(!controls){
      controls=document.createElement('div');controls.id='series-controls';controls.className='sector-filter';
      controls.innerHTML='<label>Desde<select id="series-from"></select></label><label>Hasta<select id="series-to"></select></label><button type="button" class="quiet-button" id="series-reset">Restablecer período</button><button type="button" class="quiet-button" id="series-svg">Descargar SVG</button><button type="button" class="quiet-button" id="series-png">Descargar PNG</button>';
      $('statistics-chart').closest('.chart-frame').before(controls);
      const tools=document.createElement('div');tools.className='ds-explorer-tools';
      tools.innerHTML='<label>Vista<select id="ds-series-mode"><option value="line">Línea</option><option value="bar">Barras</option><option value="table">Tabla</option></select></label><label>Comparar con<select id="ds-series-compare"><option value="">Sin comparación</option></select></label><button type="button" class="quiet-button" id="ds-series-json">JSON serie principal</button><button type="button" class="quiet-button" id="ds-series-share">Copiar enlace</button><span id="ds-series-feedback" role="status"></span>';
      controls.after(tools);
      const quick=document.createElement('div');quick.className='ds-period-presets';quick.setAttribute('role','group');quick.setAttribute('aria-label','Período de referencia');
      for(const [label,years] of [['1 año',1],['2 años',2],['5 años',5],['Todo',0]]){const b=document.createElement('button');b.type='button';b.className='quiet-button';b.textContent=label;b.onclick=()=>{const item=statistics.indicators.find(x=>x.id===$('indicator-select').value);const obs=validObservations(item);if(!obs.length)return;const end=String(obs.at(-1).period),m=end.match(/^(\d{4})(.*)$/);if(!m)return;const start=years?String(Number(m[1])-years)+m[2]:String(obs[0].period);$('series-from').value=String(obs.find(x=>String(x.period)>=start)?.period||obs[0].period);$('series-to').value=end;drawChart(item.id);ensureSeriesChart();};quick.append(b);}
      controls.before(quick);
      const exports=document.createElement('details');exports.className='ds-export-menu';exports.innerHTML='<summary>Descargar / compartir resultados</summary><div class="ds-export-actions"></div>';tools.after(exports);
      const actions=exports.querySelector('div');for(const id of ['download-series','series-svg','series-png','ds-series-json','ds-series-share']){if($(id))actions.append($(id));}

      $('ds-series-mode').onchange=()=>{seriesMode=$('ds-series-mode').value;drawChart($('indicator-select').value);if(seriesMode!=='table')ensureSeriesChart()};
      $('ds-series-compare').onchange=()=>{seriesCompareId=$('ds-series-compare').value;drawChart($('indicator-select').value);if(seriesMode!=='table')ensureSeriesChart()};
      $('ds-series-json').onclick=()=>{const item=statistics.indicators.find(x=>x.id===$('indicator-select').value);if(!item)return;const a=document.createElement('a');const href=URL.createObjectURL(new Blob([JSON.stringify({...item,selection:{from:$('series-from').value,to:$('series-to').value,count:seriesSelection.length},observations:seriesSelection},null,2)],{type:'application/json'}));a.href=href;a.download=item.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(href),2000)};
      $('ds-series-share').onclick=async()=>{try{await navigator.clipboard.writeText(location.href);$('ds-series-feedback').textContent='Enlace copiado.'}catch{$('ds-series-feedback').textContent='Copia la dirección del navegador.'}};
      const redraw=()=>{drawChart($('indicator-select').value);if(seriesMode!=='table')ensureSeriesChart()};
      $('series-from').onchange=()=>{if($('series-from').value>$('series-to').value)$('series-to').value=$('series-from').value;redraw();};
      $('series-to').onchange=()=>{if($('series-to').value<$('series-from').value)$('series-from').value=$('series-to').value;redraw();};
      $('series-reset').onclick=()=>{seriesRangeId='';redraw();};
      $('series-svg').onclick=()=>saveSeriesImage(false);
      $('series-png').onclick=()=>saveSeriesImage(true);
    }
    const compare=$('ds-series-compare');
    if(compare.dataset.primary!==item.id){
      const same=(statistics.indicators||[]).filter(x=>x.id!==item.id&&!x.snapshot&&!item.snapshot&&item.unit&&item.source&&item.frequency&&item.territorial_level&&x.unit===item.unit&&x.source===item.source&&x.frequency===item.frequency&&x.territorial_level===item.territorial_level);
      compare.replaceChildren(new Option('Sin comparación',''),...same.map(x=>new Option(x.title,x.id)));
      compare.value=same.some(x=>x.id===seriesCompareId)?seriesCompareId:'';
      seriesCompareId=compare.value;compare.disabled=!same.length;compare.dataset.primary=item.id;
    }
    const from=$('series-from'),to=$('series-to');
    if(seriesRangeId!==item.id){
      from.replaceChildren(...all.map(x=>new Option(x.period,x.period)));to.replaceChildren(...all.map(x=>new Option(x.period,x.period)));
      from.selectedIndex=0;to.selectedIndex=all.length-1;seriesRangeId=item.id;
      if(seriesInitial){const query=new URLSearchParams(location.search);for(const [el,k] of [[from,'from'],[to,'to']]){if([...el.options].some(o=>o.value===query.get(k)))el.value=query.get(k)};if(from.value>to.value){from.selectedIndex=0;to.selectedIndex=all.length-1}const m=query.get('view');if(['line','bar','table'].includes(m)){seriesMode=m;$('ds-series-mode').value=m}seriesInitial=false;}

    }
    for(const id of ['series-from','series-to','series-reset','series-svg','series-png'])$(id).disabled=!all.length;
    const link=new URL(location.href);link.searchParams.set('indicator',item.id);link.searchParams.set('from',from.value);link.searchParams.set('to',to.value);link.searchParams.set('view',seriesMode);if(seriesCompareId)link.searchParams.set('compare',seriesCompareId);else link.searchParams.delete('compare');history.replaceState(history.state,'',link);
    return all.filter(x=>x.period>=from.value&&x.period<=to.value);
  }
  function seriesSVG(item,points,secondary=null,paired=null,mode='line'){
    const ns='http://www.w3.org/2000/svg';
    const node=(tag,attrs={},text)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text!==undefined)el.textContent=text;return el;};
    const svg=node('svg',{xmlns:ns,viewBox:'0 0 900 470',width:900,height:470,role:'img','aria-label':item.title,style:'width:100%;height:auto;display:block;'});
    svg.append(node('rect',{width:900,height:470,fill:'#fff'}));
    const txt=(x,y,t,size=13,anchor='start',color='#334155')=>node('text',{x,y,'font-size':size,'text-anchor':anchor,fill:color,'font-family':'Arial,sans-serif'},t);
    const wrap=(value,max=92)=>{const words=String(value||'').split(/\s+/),lines=[];let line='';for(const word of words){if(line&&(line+' '+word).length>max){lines.push(line);line=word;}else line+=(line?' ':'')+word;}if(line)lines.push(line);return lines;};
    svg.append(txt(24,25,'TechScope Chile · Estadísticas oficiales',13,'start','#0F766E'));
    wrap(item.title+(secondary?' / '+secondary.title:''),90).slice(0,2).forEach((line,j)=>svg.append(txt(24,48+j*18,line,16,'start','#0B2545')));
    if(!points.length){svg.append(txt(450,230,'Sin observaciones disponibles',18,'middle'));return svg;}
    const L=92,R=25,T=110,B=105,W=900,H=470;
    const values=points.map(x=>Number(x.value)).concat((paired||[]).map(x=>x.secondary).filter(v=>v!==null));let min=Math.min(...values),max=Math.max(...values);if(mode==='bar'){min=Math.min(0,min);max=Math.max(0,max);}
    if(min===max){const pad=Math.max(1,Math.abs(min)*0.05);min-=pad;max+=pad;}
    const pos=(i,v)=>[L+(W-L-R)*(points.length===1?.5:i/(points.length-1)),H-B-(H-B-T)*(v-min)/(max-min)];
    for(let j=0;j<=4;j++){const value=min+(max-min)*j/4,y=pos(0,value)[1];svg.append(node('line',{x1:L,x2:W-R,y1:y,y2:y,stroke:'#CBD5E1','stroke-dasharray':'3 4'}),txt(L-8,y+4,fmtValue(value,item.unit,2),11,'end'));}
    svg.append(txt(L,T-12,item.unit||'Unidad no declarada',11));
    const series=[{values:points.map(p=>Number(p.value)),color:'#0B4C81'}];if(secondary)series.push({values:paired.map(x=>x.secondary),color:'#7653A5'});
    for(const [j,d] of series.entries()){
      if(mode==='bar'){const step=(W-L-R)/Math.max(1,points.length),w=Math.min(34,step*.72/series.length),zero=pos(0,0)[1];d.values.forEach((v,i)=>{if(v===null)return;const x=L+step*(i+.5)+(j-(series.length-1)/2)*w,y=pos(i,v)[1];svg.append(node('rect',{x:x-w*.44,y:Math.min(y,zero),width:w*.88,height:Math.max(1,Math.abs(y-zero)),fill:d.color}));});}
      else{let segment=[];const flush=()=>{if(segment.length>1)svg.append(node('polyline',{points:segment.join(' '),fill:'none',stroke:d.color,'stroke-width':2.5,'stroke-dasharray':j?'6 3':'none','stroke-linejoin':'round'}));segment=[]};d.values.forEach((v,i)=>{if(v===null){flush();return;}const [cx,cy]=pos(i,v);segment.push([cx,cy].join(','));if(points.length<=24||j)svg.append(node('circle',{cx,cy,r:2.7,fill:d.color}));});flush();}
    }
    if(secondary){svg.append(txt(L,85,'Azul: serie principal · Violeta: serie secundaria',11));}
    for(const i of [...new Set([0,Math.floor((points.length-1)/2),points.length-1])])svg.append(txt((mode==='bar'?L+(W-L-R)*(i+.5)/points.length:pos(i,min)[0]),H-B+20,points[i].period,11,i===0?'start':i===points.length-1?'end':'middle'));
    svg.append(txt(24,411,points.length+' observaciones · '+points[0].period+' a '+points.at(-1).period+' · '+(item.frequency||''),12));
    wrap('Fuente: '+(item.source||'Fuente no declarada'),114).slice(0,2).forEach((line,j)=>svg.append(txt(24,430+j*14,line,11)));
    svg.append(txt(24,462,'Sin imputación de valores faltantes · selguetagodoy.github.io/techscope-chile/',10));
    return svg;
  }
  function saveSeriesImage(png){
    if(!seriesExportSVG||!seriesSelection.length)return;
    const id=$('indicator-select').value+(seriesCompareId?'--'+seriesCompareId:'')+(seriesMode==='bar'?'-barras':'');
    const blob=new Blob([new XMLSerializer().serializeToString(seriesExportSVG)],{type:'image/svg+xml;charset=utf-8'});
    const save=(data,name)=>{const url=URL.createObjectURL(data),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);};
    if(!png){save(blob,id+'.svg');return;}
    const u=URL.createObjectURL(blob),image=new Image();
    image.onload=()=>{const c=document.createElement('canvas');c.width=1800;c.height=940;c.getContext('2d').drawImage(image,0,0,c.width,c.height);c.toBlob(b=>{if(b)save(b,id+'.png');},'image/png');URL.revokeObjectURL(u);};
    image.onerror=()=>{URL.revokeObjectURL(u);$('series-summary').textContent+=' No se pudo generar PNG; descarga SVG.';};image.src=u;
  }
  function renderComparisonSeries(item,points,secondary,periodLabel,display,table){
    let panel=$('ds-series-comparison-panel');
    if(!panel){panel=document.createElement('section');panel.id='ds-series-comparison-panel';panel.className='ds-series-method';panel.setAttribute('aria-label','Comparación de series');table.after(panel);}
    panel.hidden=!secondary;panel.replaceChildren();
    if(!secondary)return null;
    const lookup=new Map(validObservations(secondary).map(x=>[x.period,Number(x.value)]));
    const rows=points.map(x=>({period:x.period,primary:Number(x.value),secondary:lookup.has(x.period)?lookup.get(x.period):null}));
    const overlap=rows.filter(x=>x.secondary!==null).length;
    panel.innerHTML='<h3>Comparación de observaciones</h3><p>'+esc(item.title)+' / '+esc(secondary.title)+' · '+esc(item.unit)+'</p><p class="data-note">'+overlap+' períodos coincidentes de '+rows.length+'. Se alinean períodos exactos; las observaciones faltantes no se imputan. Series con igual unidad, fuente, frecuencia y nivel territorial; sus universos pueden diferir y no deben sumarse.</p><p><a href="'+esc(secondary.source_url||'#')+'" target="_blank" rel="noopener noreferrer">Fuente de la segunda serie</a></p><button type="button" class="quiet-button" id="ds-compare-csv">CSV comparación</button><div class="table-scroll" role="region" aria-label="Comparación de series" tabindex="0"><table class="data-table"><caption>Observaciones alineadas por período</caption><thead><tr><th scope="col">Período</th><th scope="col">'+esc(item.title)+'</th><th scope="col">'+esc(secondary.title)+'</th></tr></thead><tbody>'+rows.slice().reverse().map(r=>'<tr><th scope="row">'+esc(periodLabel(r.period))+'</th><td>'+esc(display(r.primary))+'</td><td>'+esc(r.secondary===null?'Sin observación':display(r.secondary))+'</td></tr>').join('')+'</tbody></table></div>';
    $('ds-compare-csv').disabled=!rows.length;
    $('ds-compare-csv').onclick=()=>{const csv=[['period','primary_indicator','primary_value','secondary_indicator','secondary_value','unit','source'],...rows.map(x=>[x.period,item.id,x.primary,secondary.id,x.secondary??'',item.unit,item.source])].map(r=>r.map(csvCell).join(',')).join('\r\n');const a=document.createElement('a');const href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));a.href=href;a.download='techscope-comparacion-series.csv';a.click();setTimeout(()=>URL.revokeObjectURL(href),2000)};
    return rows;
  }
  function saveWorkbook(sheets,name){
    const enc=new TextEncoder(),xml=v=>String(v??'').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
    const files={},ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main',rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships',pkg='http://schemas.openxmlformats.org/package/2006/relationships',decl='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    files['[Content_Types].xml']=decl+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+sheets.map((_,i)=>'<Override PartName="/xl/worksheets/sheet'+(i+1)+'.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>').join('')+'</Types>';
    files['_rels/.rels']=decl+'<Relationships xmlns="'+pkg+'"><Relationship Id="rId1" Type="'+rel+'/officeDocument" Target="xl/workbook.xml"/></Relationships>';
    files['xl/workbook.xml']=decl+'<workbook xmlns="'+ns+'" xmlns:r="'+rel+'"><sheets>'+sheets.map(([label],i)=>'<sheet name="'+xml(label)+'" sheetId="'+(i+1)+'" r:id="rId'+(i+1)+'"/>').join('')+'</sheets></workbook>';
    files['xl/_rels/workbook.xml.rels']=decl+'<Relationships xmlns="'+pkg+'">'+sheets.map((_,i)=>'<Relationship Id="rId'+(i+1)+'" Type="'+rel+'/worksheet" Target="worksheets/sheet'+(i+1)+'.xml"/>').join('')+'</Relationships>';
    const col=i=>{let a='';for(i++;i;i=Math.floor((i-1)/26))a=String.fromCharCode(65+(i-1)%26)+a;return a;};
    sheets.forEach(([,rows],i)=>{files['xl/worksheets/sheet'+(i+1)+'.xml']=decl+'<worksheet xmlns="'+ns+'"><sheetData>'+rows.map((row,j)=>'<row r="'+(j+1)+'">'+row.map((v,k)=>v==null?'':typeof v==='number'&&Number.isFinite(v)?'<c r="'+col(k)+(j+1)+'"><v>'+v+'</v></c>':'<c r="'+col(k)+(j+1)+'" t="inlineStr"><is><t xml:space="preserve">'+xml(v)+'</t></is></c>').join('')+'</row>').join('')+'</sheetData></worksheet>';});
    const crc=b=>{let c=0xffffffff;for(const v of b){c^=v;for(let j=0;j<8;j++)c=(c>>>1)^((c&1)?0xedb88320:0)}return(c^0xffffffff)>>>0};
    const parts=[],central=[];let offset=0,centralSize=0;const header=(n,fields)=>{const a=new Uint8Array(n),d=new DataView(a.buffer);for(const [i,v,bytes] of fields)bytes===2?d.setUint16(i,v,true):d.setUint32(i,v,true);return a};
    for(const [path,value] of Object.entries(files)){const n=enc.encode(path),b=enc.encode(value),c=crc(b),size=b.length;const local=header(30,[[0,0x04034b50,4],[4,20,2],[12,33,2],[14,c,4],[18,size,4],[22,size,4],[26,n.length,2]]);parts.push(local,n,b);const record=header(46,[[0,0x02014b50,4],[4,20,2],[6,20,2],[14,33,2],[16,c,4],[20,size,4],[24,size,4],[28,n.length,2],[42,offset,4]]);central.push(record,n);centralSize+=46+n.length;offset+=30+n.length+size;}
    const count=Object.keys(files).length,end=header(22,[[0,0x06054b50,4],[8,count,2],[10,count,2],[12,centralSize,4],[16,offset,4]]);
    const url=URL.createObjectURL(new Blob([...parts,...central,end],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})),a=document.createElement('a');a.href=url;a.download=name+'.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
  }
  function updateAdvanced(item,points,secondary,paired,table){
    let panel=$('ds-advanced');if(!panel){panel=document.createElement('details');panel.id='ds-advanced';panel.className='ds-series-method';table.after(panel);}
    const summary=document.createElement('summary');summary.textContent='Análisis avanzado · distribución, calendario térmico y Excel';panel.replaceChildren(summary);
    const button=document.createElement('button');button.type='button';button.className='quiet-button';button.id='ds-series-xlsx';button.textContent='Descargar Excel (.xlsx)';button.disabled=!points.length;
    button.onclick=()=>{const rows=secondary?[['Periodo',item.title,secondary.title,'Unidad'],...paired.map(x=>[x.period,x.primary,x.secondary,item.unit])]:[['Periodo','Valor','Unidad'],...points.map(x=>[x.period,Number(x.value),item.unit])];const meta=[['Campo','Serie principal','Serie secundaria'],...['id','title','unit','frequency','territorial_level','source','source_url','period_start','period_end'].map(k=>[k,item[k],secondary?.[k]]),['Seleccion desde',points[0]?.period],['Seleccion hasta',points.at(-1)?.period],['Nota','Sin imputación; observaciones alineadas por período exacto.']];saveWorkbook([['Observaciones',rows],['Metadatos',meta]],item.id+(secondary?'--'+secondary.id:''));};panel.append(button);
    const content=document.createElement('div');content.id='ds-advanced-content';panel.append(content);
    const render=()=>{if(!panel.open||content.childElementCount||!points.length)return;const h=document.createElement('h3');h.textContent='Distribución de valores de la serie principal';content.append(h);const vals=points.map(x=>Number(x.value)),min=Math.min(...vals),max=Math.max(...vals),bins=min===max?1:Math.min(10,Math.max(3,Math.ceil(Math.sqrt(vals.length)))),step=bins===1?1:(max-min)/bins,counts=Array(bins).fill(0);for(const v of vals)counts[Math.min(bins-1,Math.floor((v-min)/step))]++;
      const hist=document.createElement('div');hist.className='ds-histogram';hist.setAttribute('aria-label','Distribución de observaciones por intervalo');const largest=Math.max(...counts);counts.forEach((n,i)=>{const lo=min+i*step,hi=bins===1?max:min+(i+1)*step;const row=document.createElement('div');const label=document.createElement('span');label.textContent=fmtValue(lo,item.unit,2)+(bins===1?'':' – '+fmtValue(hi,item.unit,2));const rail=document.createElement('span');rail.className='ds-reg-rail';const fill=document.createElement('i');fill.style.width=(100*n/largest)+'%';rail.append(fill);const count=document.createElement('strong');count.textContent=n;row.append(label,rail,count);hist.append(row)});content.append(hist);
      const note=document.createElement('p');note.className='data-note';note.textContent='Frecuencia de observaciones en intervalos de igual amplitud; no representa distribución de personas ni hogares.';content.append(note);
      if(item.frequency!=='mensual')return;
      const valid=points.filter(x=>/^\d{4}-\d{2}$/.test(x.period));if(!valid.length)return;const by=new Map(valid.map(x=>[x.period,Number(x.value)])),years=[...new Set(valid.map(x=>x.period.slice(0,4)))].sort().reverse();
      const title=document.createElement('h3');title.textContent='Calendario térmico mensual';content.append(title);const wrap=document.createElement('div');wrap.className='table-scroll';wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Mapa de calor mensual');
      const t=document.createElement('table');t.className='data-table ds-heatmap';const hd=t.createTHead().insertRow();for(const m of ['Año','Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']){const th=document.createElement('th');th.scope='col';th.textContent=m;hd.append(th)}const body=t.createTBody();
      for(const y of years){const tr=body.insertRow();const th=document.createElement('th');th.scope='row';th.textContent=y;tr.append(th);for(let i=1;i<=12;i++){const period=y+'-'+String(i).padStart(2,'0'),v=by.get(period),td=tr.insertCell();td.textContent=v===undefined?'—':fmtValue(v,item.unit,1);if(v!==undefined){const ratio=max===min?.5:(v-min)/(max-min);td.style.backgroundColor='rgba(0,184,212,'+(.10+.35*ratio)+')';td.title=period+' · '+v+' '+item.unit;}}}wrap.append(t);content.append(wrap);const legend=document.createElement('p');legend.className='data-note';legend.textContent='Intensidad relativa al mínimo y máximo del período seleccionado. — = sin observación dentro de la selección.';content.append(legend);
    };panel.ontoggle=render;render();
  }
  function drawChart(id) {
    const item=(statistics.indicators||[]).find(x=>x.id===id);if(!item)return;
    const all=validObservations(item),points=seriesControls(item,all),staticChart=$('statistics-chart-static'),canvas=$('statistics-chart'),frame=canvas.closest('.chart-frame');
    seriesSelection=points;
    const periodLabel=value=>{
      const month=String(value||'').match(/^(\d{4})-(\d{2})$/);
      if(month)return monthFormatter.format(new Date(month[1]+'-'+month[2]+'-15T12:00:00Z')).replace(/\./g,'');
      const quarter=String(value||'').match(/^(\d{4})-T([1-4])$/i);
      return quarter?'T'+quarter[2]+' '+quarter[1]:String(value||'');
    };
    const begin=item.period_start||all[0]?.period||'',end=item.period_end||all.at(-1)?.period||'';
    $('indicator-note').innerHTML=esc(item.source||'Fuente no declarada')+' · '+esc(item.frequency||'frecuencia no declarada')+' · '+esc(periodLabel(begin))+' a '+esc(periodLabel(end))+' · <a href="'+esc(item.source_url||'#')+'" target="_blank" rel="noopener noreferrer">Fuente original ↗</a>'+(item.snapshot?' · instantánea '+esc(item.as_of||''):'');
    $('download-series').disabled=!points.length;
    const unit=item.unit||'Unidad no informada',last=points.at(-1),first=points[0],change=yearChange({...item,observations:points});
    const display=value=>fmtValue(value,unit,2);
    let facts=$('series-facts'),table=$('series-observations');
    if(!facts){facts=document.createElement('div');facts.id='series-facts';facts.className='series-facts';facts.setAttribute('aria-live','polite');$('series-summary').after(facts);table=document.createElement('details');table.id='series-observations';table.className='series-observations';frame.after(table);}
    const factRows=[['Último valor',display(last?.value),unit+' · '+periodLabel(last?.period)],['Primer dato',display(first?.value),periodLabel(first?.period)],['Observaciones',String(points.length),item.frequency||'Frecuencia no informada']];
    if(change!==null)factRows.push(['Variación a 12 meses',(change>=0?'+':'')+fmtPercent(change),'Comparación con el mismo período del año anterior']);
    if(points.length>1&&points.length<8){const prev=Number(points.at(-2).value),current=Number(last.value);if(prev!==0)factRows.push(['Variación del último período',(current>=prev?'+':'')+fmtPercent(100*(current/prev-1)),'Comparación con la observación inmediatamente anterior']);}
    facts.innerHTML=factRows.map(([name,value,note])=>'<div><span>'+esc(name)+'</span><strong>'+esc(value)+'</strong><small>'+esc(note)+'</small></div>').join('');
    const rows=points.slice().reverse().map(point=>{const i=points.indexOf(point),prior=i>0?Number(points[i-1].value):null,value=Number(point.value),variation=prior===null||prior===0?'—':((value>=prior?'+':'')+fmtPercent(100*(value/prior-1)));return '<tr><th scope="row">'+esc(periodLabel(point.period))+'</th><td class="num">'+esc(display(point.value))+'</td><td class="num">'+esc(variation)+'</td></tr>';}).join('');
    table.innerHTML='<summary>Consultar valores y cambios por período ('+points.length+')</summary><div class="table-scroll" role="region" aria-label="Observaciones de la serie" tabindex="0"><table class="data-table"><caption>'+esc(item.title)+' · '+esc(unit)+'</caption><thead><tr><th scope="col">Período</th><th scope="col">Valor</th><th scope="col">Cambio</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
    let method=$('ds-series-method');if(!method){method=document.createElement('details');method.id='ds-series-method';method.className='ds-series-method';table.after(method)}
    const fields=[['Indicador',item.title],['Unidad',unit],['Fuente primaria',item.source],['Frecuencia',item.frequency],['Cobertura territorial',item.territorial_level],['Inicio / fin de referencia',[begin,end].filter(Boolean).join(' / ')],['Actualización de origen',item.captured_at||statistics.generated_at],['Definición',item.definition||item.description],['Método de cálculo',item.methodology||item.method],['Universo',item.universe],['Limitaciones',item.limitations]];
    method.innerHTML='<summary>Ficha metodológica y trazabilidad</summary><dl>'+fields.map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v||'No documentado en esta serie')+'</dd>').join('')+'</dl><p>Los valores faltantes no se imputan. Los ceros publicados se conservan. Las unidades no equivalentes no se comparan.</p>';
    $('ds-series-json').disabled=!points.length;
    if(seriesMode==='table'){table.open=true;}
    const secondary=(statistics.indicators||[]).find(x=>x.id===seriesCompareId);
    const comparisonRows=renderComparisonSeries(item,points,secondary,periodLabel,display,table);
    seriesExportSVG=seriesSVG(item,points,secondary,comparisonRows,seriesMode);
    updateAdvanced(item,points,secondary,comparisonRows,table);

    canvas.setAttribute('aria-label',item.title+(secondary?' y '+secondary.title:'')+' · '+unit);
    const short=points.length<8;
    $('series-summary').textContent=!points.length?'Sin observaciones disponibles.':short?'Serie corta: se muestra el cambio entre períodos; no se interpreta como tendencia.':item.snapshot?'Instantánea de referencia. No implica una serie continua.':'La variación anual compara períodos equivalentes; los intervalos sin datos no se imputan.';
    if(secondary)$('series-summary').textContent+=' La comparación conserva las observaciones faltantes sin imputar.';
    for(const control of ['series-svg','series-png'])if($(control))$(control).disabled=seriesMode==='table'||short||!points.length;
    if(seriesMode==='table'||short||!points.length){table.open=true;if(chart){chart.destroy();chart=null;}frame.hidden=true;canvas.hidden=true;if(staticChart)staticChart.hidden=true;return;}
    frame.hidden=false;
    if(!window.Chart){
      canvas.hidden=true;
      if(staticChart){
        staticChart.hidden=false;
        staticChart.src=!secondary&&seriesMode==='line'&&points.length===all.length?new URL('data/series/'+encodeURIComponent(item.id)+'.svg',appRoot).href:'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(seriesExportSVG));
        staticChart.alt='Gráfico estático de '+item.title+'; unidad '+unit+'; '+points.length+' observaciones; fuente '+(item.source||'no informada');
        staticChart.onerror=()=>{staticChart.hidden=true;frame.hidden=true;$('series-summary').textContent+=' No se pudo cargar el SVG estático; consulta los valores tabulados.';};
      }
      $('series-summary').textContent+=' El SVG estático conserva la visualización sin bibliotecas externas.';return;
    }
    if(canvas.closest('[data-view]')?.hidden)return;
    if(chart)chart.destroy();canvas.hidden=false;if(staticChart)staticChart.hidden=true;
    const dark=document.documentElement.dataset.theme==='dark',palette=dark?{line:'#00E5F0',area:'rgba(0,229,240,.16)',grid:'#243746',text:'#B8C7D4',tooltip:'#122231',tipText:'#F1F5F9',marker:'#FBBF24'}:{line:'#087F80',area:'rgba(8,127,128,.09)',grid:'#DCE4EC',text:'#58677C',tooltip:'#FFFFFF',tipText:'#0B192C',marker:'#89602C'};
    const markers=item.annotations||(item.id==='subtel-5g-connections'?[{year:'2021',label:'Inicio del despliegue 5G'}]:[]);
    const markerPlugin={id:'techscopeMarkers',afterDraw(instance){if(!markers.length)return;const x=instance.scales.x,area=instance.chartArea,ctx=instance.ctx;markers.forEach(marker=>{const index=points.findIndex(point=>String(point.period).startsWith(String(marker.year||marker.period||'')));if(index<0)return;const px=x.getPixelForValue(index);ctx.save();ctx.strokeStyle=palette.marker;ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(px,area.top);ctx.lineTo(px,area.bottom);ctx.stroke();ctx.fillStyle=palette.marker;ctx.font='12px Inter,Arial,sans-serif';ctx.fillText(marker.label||'Hito',Math.min(px+5,area.right-150),area.top+14);ctx.restore();});}};
    const datasets=[{label:item.title,data:points.map(point=>Number(point.value)),borderColor:palette.line,backgroundColor:palette.area,borderWidth:2.5,pointRadius:context=>context.dataIndex===points.length-1?4:points.length<=12?2:0,pointBackgroundColor:palette.line,pointBorderColor:palette.tooltip,pointHoverRadius:5,tension:0,fill:!secondary}];
    if(secondary)datasets.push({label:secondary.title,data:comparisonRows.map(x=>x.secondary),borderColor:dark?'#A78BFA':'#7653A5',backgroundColor:dark?'rgba(167,139,250,.5)':'rgba(118,83,165,.45)',borderDash:[6,3],borderWidth:2,pointRadius:2,tension:0,fill:false,spanGaps:false});
    chart=new Chart(canvas,{type:seriesMode==='bar'?'bar':'line',data:{labels:points.map(point=>periodLabel(point.period)),datasets},plugins:[markerPlugin],options:{responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false},plugins:{legend:{display:!!secondary,labels:{color:palette.text}},tooltip:{backgroundColor:palette.tooltip,titleColor:palette.tipText,bodyColor:palette.tipText,borderColor:palette.grid,borderWidth:1,bodyFont:{family:'Inter'},callbacks:{label:context=>context.dataset.label+': '+fmtValue(context.raw,unit,1)+' '+unit}}},scales:{x:{ticks:{maxTicksLimit:8,color:palette.text,font:{family:'Inter'}},grid:{display:false}},y:{title:{display:true,text:unit,color:palette.text},beginAtZero:seriesMode==='bar',ticks:{color:palette.text,font:{family:'Inter'},callback:value=>fmtValue(value,unit,1)},border:{display:false,dash:[3,4]},grid:{color:palette.grid,tickBorderDash:[3,4]}}}}});
  }
  function downloadSelectedSeries(id) {
    const item=(statistics.indicators||[]).find(x=>x.id===id); if(!item) return;
    const rows=[['period','value','unit','indicator','source'],...seriesSelection.map(x=>[x.period,x.value,item.unit,item.title,item.source])];
    const csv=rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));a.download=`${item.id}.csv`;a.click();URL.revokeObjectURL(a.href);
  }
  function territoryRows(level, service, regionCode='') {
    const extended=window.TechScopeInclusion?.rows(level,service,regionCode);if(extended)return regionCode?extended.filter(r=>String(r.regionCode||r.code).padStart(2,'0')===regionCode):extended;
    const dataset=statistics.territories||{};
    let rows=level==='commune'&&dataset.communes?.length?dataset.communes:dataset.regions||[];
    if(regionCode) rows=rows.filter(x=>String(x.region_code).padStart(2,'0')===regionCode);
    return rows.map(r=>({name:r.commune||r.region,code:r.territory_code||r.region_code,regionCode:String(r.region_code||r.territory_code||'').padStart(2,'0'),level:r.level||'region',yes:r.services?.[service]?.yes,total:r.services?.[service]?.total,pct:r.services?.[service]?.percent}));
  }
  function renderRegions() {
    const rows=(statistics.territories?.regions||[]).slice().sort((a,b)=>String(a.region).localeCompare(String(b.region),'es'));
    const bar=(v)=>v==null?'—':'<div class="inline-bar"><span style="width:'+Math.max(0,Math.min(100,Number(v)))+'%"></span><b>'+fmtPercent(v)+'</b></div>';
    $('region-table').innerHTML=rows.length?rows.map(r=>'<tr><td>'+esc(r.region||'')+'</td><td>'+bar(r.services?.fixed?.percent)+'</td><td>'+bar(r.services?.mobile?.percent)+'</td><td>'+bar(r.services?.satellite?.percent)+'</td></tr>').join(''):'<tr><td colspan="4">Información regional no disponible.</td></tr>';
    $('regional-meta').textContent=`${statistics.territories?.reference_period||'2024'} · INE · hogares que declaran el servicio`;
    if(rows.length){
      const total=document.createElement('tr');total.className='national-total';
      const stats=['fixed','mobile','satellite'].map(k=>{const valid=rows.every(r=>r.services?.[k]?.yes!=null&&r.services?.[k]?.total>0);const yes=rows.reduce((n,r)=>n+Number(r.services?.[k]?.yes||0),0),den=rows.reduce((n,r)=>n+Number(r.services?.[k]?.total||0),0);return valid&&den?100*yes/den:null;});
      total.innerHTML='<th scope="row">Total país (agregado)</th>'+stats.map(v=>'<td>'+bar(v)+'</td>').join('');$('region-table').appendChild(total);
    }

  }
  let thresholds=[25,50,75];
  function mapUnit(){return window.TechScopeInclusion?.metric($('map-service').value)?.unit||'%';}
  function mapValue(v){return v==null?'Sin dato':`${fmtValue(v,mapUnit(),1)} ${mapUnit()}`;}
  function updateLegend(rows){
    const vals=rows.map(r=>r.pct).filter(v=>v!=null&&Number.isFinite(Number(v))).map(Number).sort((a,b)=>a-b);
    const q=p=>{const i=(vals.length-1)*p, lo=Math.floor(i);return vals[lo]+(vals[Math.ceil(i)]-vals[lo])*(i-lo);};
    const fixed=$('map-scale')?.value==='fixed'&&mapUnit()==='%';thresholds=fixed?[25,50,75]:vals.length?[q(.25),q(.5),q(.75)]:[25,50,75];
    const edges=fixed?[0,25,50,75,100]:[vals.length?vals[0]:0,...thresholds,vals.length?vals.at(-1):100];
    $('map-legend').innerHTML='<strong>'+(vals.length?(fixed?'Intervalos fijos':'Cuartiles del indicador')+' ('+esc(mapUnit())+')':'Sin datos para el indicador')+'</strong>'+edges.slice(0,4).map((v,i)=>'<span><i class="legend-swatch l'+(i+1)+'"></i>'+fmtValue(v,mapUnit(),1)+'–'+fmtValue(edges[i+1],mapUnit(),1)+'</span>').join('')+'<span><i class="legend-swatch" style="background:#E2E8F0"></i>Sin dato</span>';
  }
  function pctColor(value) {if(value==null)return '#E2E8F0';return value<thresholds[0]?'#DCE7F5':value<thresholds[1]?'#93B4DF':value<thresholds[2]?'#3B6EB5':'#0B2545';}
  function renderMap() {
    const allFeatures=window.territoryGeo?.features||[];const selectedRegion=$('territory-region')?.value;const features=selectedRegion?allFeatures.filter(f=>String(f.properties?.cut_reg).padStart(2,'0')===String(selectedRegion).padStart(2,'0')):allFeatures;
    const hasCommunes=(statistics.territories?.communes||[]).length>0||!!window.TechScopeInclusion?.loaded();
    const communeOption=$('map-level').querySelector('option[value="commune"]');communeOption.disabled=!hasCommunes;
    if(!hasCommunes&&$('map-level').value==='commune')$('map-level').value='region';
    const extMetric=window.TechScopeInclusion?.metric($('map-service').value);if(extMetric&&extMetric.aggregation==='none')$('map-level').value='commune';
    const level=$('map-level').value,service=$('map-service').value,regionCode=$('territory-region').value;
    const useCommune=level==='commune'&&hasCommunes;
    const statsRows=territoryRows(useCommune?'commune':'region',service,regionCode);
    let exportGeo=$('ds-atlas-geojson');if(!exportGeo){exportGeo=document.createElement('button');exportGeo.id='ds-atlas-geojson';exportGeo.type='button';exportGeo.className='quiet-button';exportGeo.textContent='GeoJSON del mapa';$('map-note').after(exportGeo);}
    exportGeo.onclick=()=>{const by=new Map(statsRows.map(x=>[String(x.code).padStart(useCommune?5:2,'0'),x]));const data={type:'FeatureCollection',metadata:{indicator:service,unit:mapUnit(),level:useCommune?'commune':'region',region:regionCode||null,source:extMetric?.source||'Censo 2024',period:extMetric?.period||statistics.territories?.reference_period||'2024',geometry:window.territoryGeo?.metadata||{},note:'Los valores regionales se repiten en los polígonos comunales; no sumar. Los registros de infraestructura no equivalen a cobertura.'},features:features.map(f=>{const x=by.get(String(useCommune?f.properties?.cut_com:f.properties?.cut_reg).padStart(useCommune?5:2,'0'));return {...f,properties:{...f.properties,indicator:service,value:x?.pct??null,unit:mapUnit(),territorial_level:useCommune?'commune':'region'}}})};const u=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/geo+json'})),a=document.createElement('a');a.href=u;a.download='techscope-'+service+'.geojson';a.click();setTimeout(()=>URL.revokeObjectURL(u),2000)};
    exportGeo.disabled=!features.length;
    if(!features.length||!window.L){
      $('digital-map').hidden=true;$('atlas-fallback').hidden=false;$('map-legend').hidden=true;
      const sortOrder=['15','01','02','03','04','05','13','06','07','16','08','09','14','10','11','12'];
      const rows=territoryRows($('map-level').value,$('map-service').value,$('territory-region').value).sort((a,b)=>sortOrder.indexOf(a.regionCode)-sortOrder.indexOf(b.regionCode));
      $('atlas-fallback').innerHTML='<h3>Consulta territorial</h3><p>Cartografía no disponible; consulta los valores en la tabla:</p>'+rows.map(r=>'<div class="atlas-bar"><span>'+esc(r.name)+'</span><div class="inline-bar"><span style="width:'+Math.max(0,Math.min(100,mapUnit()==='%'?(r.pct||0):0))+'%"></span><b>'+esc(mapValue(r.pct))+'</b></div></div>').join('');
      $('atlas-meta').textContent='Cartografía no disponible';$('map-note').textContent='El mapa no pudo cargar. Consulta la tabla territorial y descarga las geometrías si están disponibles.';renderTerritoryTable();return;
    }
    $('digital-map').hidden=false;$('atlas-fallback').hidden=true;$('map-legend').hidden=false;
    if(!map){
      $('digital-map').setAttribute('role','region');$('digital-map').removeAttribute('tabindex');
      map=window.L.map('digital-map',{zoomControl:true,scrollWheelZoom:false,attributionControl:true}).setView([-35.5,-71],4);
      window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
    }
    if(mapLayer){map.removeLayer(mapLayer);mapLayer=null;}
    updateLegend(statsRows);
    const lookup=new Map(statsRows.map(x=>[String(x.code).padStart(useCommune?5:2,'0'),x]));
    mapLayer=window.L.geoJSON({type:'FeatureCollection',features},{attribution:window.territoryGeo?.metadata?.attribution||'Cartografía referencial; atribución disponible en Fuentes y metodología',style:feature=>{
      const p=feature.properties||{};const key=String(useCommune?p.cut_com:p.cut_reg).padStart(useCommune?5:2,'0');const data=lookup.get(key);
      return {color:'#748985',weight:.55,fillColor:pctColor(data?.pct),fillOpacity:.78};
    },onEachFeature:(feature,layer)=>{
      const p=feature.properties||{};const key=String(useCommune?p.cut_com:p.cut_reg).padStart(useCommune?5:2,'0');const data=lookup.get(key);
      const name=useCommune?(p.comuna||data?.name):(p.region||data?.name);
      layer.bindTooltip(`${esc(name||'Territorio')} · ${data?.pct==null?'Sin dato':mapValue(data.pct)}`);
      layer.on('click',()=>{if(data)showTerritory(data);});layer.on('add',()=>{const e=layer.getElement?.();if(e){e.setAttribute('role','button');e.setAttribute('aria-label',(name||'Territorio')+' · '+(data?.pct==null?'Sin dato':mapValue(data.pct)));e.setAttribute('tabindex','-1');e.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();if(data)showTerritory(data);}});}});layer.on('mouseover',()=>layer.setStyle({weight:2,color:'#087F80',fillOpacity:.9}));layer.on('mouseout',()=>mapLayer?.resetStyle(layer));
    }}).addTo(map);
    const bounds=mapLayer.getBounds();if(bounds.isValid())map.fitBounds(bounds,{padding:[8,8]});
    const mapYear=window.territoryGeo?.metadata?.reference_year||'referencial';
    $('atlas-meta').textContent=`${features.length} polígonos comunales · ${useCommune?'datos comunales':'valores regionales'} · DPA ${mapYear}`;
    if(extMetric){
      const scaleNote=useCommune?'Dato comunal.':'Dato agregado a nivel regional; las comunas de cada región comparten color.';
      const caveat=extMetric.group==='Infraestructura'?' Los registros georreferenciados no equivalen a cobertura efectiva.':'';
      $('map-note').textContent=`${extMetric.label} · ${extMetric.period} · ${extMetric.source}. ${scaleNote} Gris: sin dato.${caveat}`;
    }else{
      $('map-note').textContent=useCommune?'Datos comunales censales. Las comunas sin observación se muestran sin color.':'Dato censal agregado a nivel regional; las comunas de cada región comparten color.';
    }
    renderTerritoryTable();
  }
  function showTerritory(data) { const m=window.TechScopeInclusion?.metric($('map-service').value);if(m){$('map-note').textContent=`${data.name}: ${mapValue(data.pct)}${data.yes!=null?' · '+fmtNum(data.yes)+' hogares':''}. ${m.period} · ${m.source}`;window.TechScopeInclusion?.selectCommune(data.code);return;} $('map-note').textContent=`${data.name}: ${fmtPercent(data.pct)} de hogares (${fmtNum(data.yes)} de ${fmtNum(data.total)}). Período de referencia ${statistics.territories?.reference_period||'2024'}.`; }
  function renderTerritoryTable() {
    const level=$('map-level').value, service=$('map-service').value, regionCode=$('territory-region').value;
    const rows=territoryRows(level,service,regionCode).sort((a,b)=>(b.pct??-1)-(a.pct??-1));
    const visible=rows;const header=$('territory-table').closest('table').querySelectorAll('th');header[1].textContent='Hogares (n)';header[2].textContent=mapUnit()==='%'?'Porcentaje':'Valor ('+mapUnit()+')';
    $('territory-table').innerHTML=visible.length?visible.map(r=>`<tr><td><button type="button" class="quiet-button territory-select" data-territory="${esc(String(r.code))}" aria-label="Consultar ${esc(r.name||"territorio")}">${esc(r.name||"")}</button></td><td>${r.yes==null?"—":fmtNum(r.yes)}</td><td>${r.pct==null?"—":esc(mapValue(r.pct))}</td></tr>`).join(''):'<tr><td colspan="3">Sin datos para este nivel territorial.</td></tr>';
    $('territory-table').querySelectorAll('button[data-territory]').forEach(btn=>btn.addEventListener('click',()=>{
      const row=rows.find(r=>String(r.code)===btn.dataset.territory);if(!row)return;
      if(level==='region'){$('territory-region').value=String(row.regionCode||row.code).padStart(2,'0');renderMap();}
      showTerritory(row);
      $('map-note').setAttribute('aria-live','polite');
    }));
  }
  function populateRegions() {
    const select=$('territory-region'), purchase=$('purchase-region');
    const regions=(statistics.territories?.regions||[]).slice().sort((a,b)=>String(a.region).localeCompare(String(b.region),'es'));
    for(const r of regions){const code=String(r.region_code||r.territory_code).padStart(2,'0');for(const target of [select,purchase]){if(!target)continue;const opt=document.createElement('option');opt.value=code;opt.textContent=r.region;target.appendChild(opt);}}
    const statusSelect=$('purchase-status');
    if(statusSelect)for(const value of [...new Set(purchases.map(x=>x.status).filter(Boolean))].sort()){const opt=document.createElement('option');opt.value=value;opt.textContent=value;statusSelect.appendChild(opt);}
  }
  function renderPurchases() {
    const meta=$('purchases-meta');if(!meta)return;
    if(!purchasesReady){meta.textContent='Consulta de compras públicas pendiente.';return;}
    const query=normalize($('purchase-search').value), globalQuery=searchTerm(), statusFilter=$('purchase-status').value, regionFilter=$('purchase-region').value;
    const selectedRegion=(statistics.territories?.regions||[]).find(r=>String(r.region_code||r.territory_code).padStart(2,'0')===regionFilter)?.region;
    const industry=currentIndustry(), industryCats=(industry?.categories||[]).filter(x=>String(x).startsWith('c'));
    const rows=purchases.filter(r=>{
      const hay=normalize([r.title,r.summary,r.organization,r.procurement_code,r.buyer].join(' '));
      const region=String(r.territory_code||r.territory||'');
      return (!query||hay.includes(query))&&(!globalQuery||hay.includes(globalQuery))&&(!industryCats.length||(r.category_ids||[]).some(c=>industryCats.includes(c)))&&(!statusFilter||String(r.status||'')===statusFilter)&&(!regionFilter||normalize(region).includes(normalize(selectedRegion||regionFilter)));
    }).sort((a,b)=>String(b.published_at||'').localeCompare(String(a.published_at||'')));
    const active=rows.filter(r=>r.active_at_last_cut===true);
    const amounts=active.filter(r=>String(r.currency||'').toUpperCase()==='CLP'&&r.amount!=null&&Number.isFinite(Number(r.amount)));
    $('purchase-kpis').innerHTML='<div><span>Licitaciones activas (selección)</span><strong>'+ (purchases.length?fmtNum(active.length):'No disponible')+'</strong></div><div><span>Monto estimado CLP (selección)</span><strong>'+(amounts.length?fmtNum(amounts.reduce((n,r)=>n+Number(r.amount),0)):'No disponible')+'</strong></div>';
    const body=$('purchase-table');
    const emptyMessage=purchases.length?'No hay licitaciones que coincidan con estos filtros.':'No hay información de compras disponible. Consulta Mercado Público para verificar oportunidades vigentes.';
    body.innerHTML=rows.length?rows.slice(0,150).map(r=>'<tr><td>'+fmtDate(r.published_at)+'</td><td><a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">'+esc(editorialTitle(r.title))+'</a><small class="procurement-id">'+esc(r.procurement_code||'')+'</small></td><td>'+esc(r.buyer||r.organization||'—')+'</td><td>'+esc(r.status||'—')+'</td><td>'+esc(r.closing_at?fmtDate(r.closing_at):(r.awarded_at?fmtDate(r.awarded_at):'—'))+'</td><td class="num">'+(r.amount==null?'—':fmtNum(r.amount)+' '+esc(r.currency||'Moneda no informada'))+'</td></tr>').join(''):'<tr><td colspan="6">'+esc(emptyMessage)+' <a href="https://www.mercadopublico.cl/" target="_blank" rel="noopener noreferrer">Mercado Público ↗</a></td></tr>';
    document.querySelector('#licitaciones .filters').hidden=!purchases.length;
    const purchaseTable=$('purchase-table').closest('.table-scroll');purchaseTable.classList.toggle('empty-purchase',!purchases.length);
    $('purchases-meta').textContent=`${fmtNum(rows.length)} de ${fmtNum(purchases.length)} licitaciones recopiladas · origen Mercado Público`;
  }
  function renderAgenda() {
    const target=$('agenda-list'),meta=$('agenda-meta');if(!target||!meta)return;
    const q=searchTerm(), rows=events.filter(r=>!q||normalize([r.title,r.summary,r.organization].join(' ')).includes(q)).sort((a,b)=>String(a.event_date||'').localeCompare(String(b.event_date||'')));
    meta.textContent=`${rows.length} próximos eventos registrados`;
    target.replaceChildren();
    const unavailable=(status.sources||[]).some(x=>x.id==='camara-agenda'&&x.status!=='ok');
    const chamberNote='<p class="empty-state">La captura de la agenda de comisiones de la Cámara no estuvo disponible en el último corte. <a href="https://www.camara.cl/legislacion/comisiones/citaciones_todas.aspx" target="_blank" rel="noopener noreferrer">Consultar citaciones oficiales</a>. Como respaldo histórico, <a href="https://www.votovisible.cl/comisiones" target="_blank" rel="noopener noreferrer">Voto Visible</a> muestra sesiones registradas; sus datos son incompletos y no confirman próximas sesiones.</p>';
    if(!rows.length){target.innerHTML=unavailable?chamberNote:'<p class="empty-state">No hay eventos registrados en las fuentes consultadas.</p>';return;}
    for(const event of rows.slice(0,12)){const card=document.createElement('article');card.className='agenda-card';card.innerHTML=`<time>${fmtDate(event.event_date)}${event.start_time?`<small>${esc(event.start_time)}</small>`:''}</time><div><span class="record-type">${esc(event.event_type|| (event.record_type==='consulta'?'Consulta pública':'Sesión institucional'))}</span><strong>${esc(event.title)}</strong><p>${esc(event.summary||'Acontecimiento institucional programado.')}</p><small>${esc(event.organization||'Cámara')} · ${esc(event.commission||'')}</small></div><a href="${esc(event.url)}" target="_blank" rel="noopener noreferrer">Fuente ↗</a>`;target.appendChild(card);}
    if(unavailable){const note=document.createElement('div');note.innerHTML=chamberNote;target.appendChild(note.firstElementChild);}
  }
  function renderSearchMeta() {
    const q=searchTerm();if(!q||!$('indicator-select'))return;
    if(!q)return;
    const matchingStats=(statistics.indicators||[]).filter(i=>normalize([i.title,i.source].join(' ')).includes(q));
    if(matchingStats.length) $('indicator-select').value=matchingStats[0].id,drawChart(matchingStats[0].id);
  }
  async function init() {
    const view=document.body.dataset.defaultView||'resumen';
    const needsRecords=['radar','buscar'].includes(view);
    const needsSources=view==='fuentes';
    const needsCatalog=view==='fuentes';
    const needsPurchases=view==='licitaciones';
    const needsStatus=['fuentes','radar'].includes(view);
    const needsTaxonomy=['radar','buscar','licitaciones'].includes(view);
    const emptyStats={indicators:[],territories:{regions:[],communes:[]}};
    const [r,s,t,st,reports,weekly,stats,eventData,deadlines,pipeline,purchaseData,catalogData] = await Promise.all([
      needsRecords?getJSON('data/records.json',[]):Promise.resolve([]),
      needsSources?getJSON('data/sources.json',[]):Promise.resolve([]),
      needsTaxonomy?getJSON('data/taxonomy.json',{categories:[],industry_presets:[]}):Promise.resolve({categories:[],industry_presets:[]}),
      needsStatus?getJSON('data/source_status.json',{overall:'not_run',sources:[]}):Promise.resolve({overall:'not_run',sources:[]}),
      view==='reportes'?getJSON('reportes/index.json',[]):Promise.resolve([]),
      view==='radar'?getJSON('data/weekly.json',{items:[],message:'Consulta el radar documental y las fuentes disponibles.'}):Promise.resolve({items:[]}),
      ['datos','licitaciones','buscar'].includes(view)?loadStatistics():Promise.resolve(emptyStats),
      ['radar','buscar'].includes(view)?getJSON('data/events.json',{items:[]}):Promise.resolve({items:[]}),
      view==='radar'?getJSON('data/deadlines.json',{items:[]}):Promise.resolve({items:[]}),
      view==='radar'?getJSON('data/pipeline_normativo.json',{items:[]}):Promise.resolve({items:[]}),
      needsPurchases?getJSON('data/purchases.json',{items:[]}):Promise.resolve({items:[]}),
      needsCatalog?getJSON('data/source-catalog.json',{items:[]}):Promise.resolve({items:[]})
    ]);
    records=r;sources=s;taxonomy=t;status=st;statistics=stats;window.territoryGeo={type:'FeatureCollection',features:[]};events=eventData.items||[];deadlineData=deadlines.items||[];pipelineData=pipeline.items||[];purchases=purchaseData.items||[];sourceCatalog=catalogData.items||[];
    if($('doc-drawer'))setupDrawer();renderDeadlines();renderPipeline();
    setStatus();if($('topic-list'))renderTopics();if($('record-type')){const orgSelect=document.createElement('select');orgSelect.id='record-org';orgSelect.setAttribute('aria-label','Organismo');orgSelect.append(new Option('Todos los organismos',''));[...new Set(records.map(x=>x.organization).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es')).forEach(x=>orgSelect.append(new Option(x,x)));const orgLabel=document.createElement('label');orgLabel.textContent='Organismo';orgLabel.append(orgSelect);$('record-type').closest('label').after(orgLabel);orgSelect.onchange=()=>{radarPage=1;renderRecords();updateURL()};}
    if($('record-list'))renderRecords();if($('source-list'))renderSources();if($('source-catalog-list'))renderSourceCatalog();if($('report-list'))renderReports(reports);if($('weekly-list'))renderWeekly(weekly);if($('indicator-select'))renderStatistics();if($('region-table')||$('purchase-region'))populateRegions();if($('purchase-search'))renderPurchases();if($('agenda-list'))renderAgenda();if($('executive-metrics'))renderExecutive();renderHomeCoverage();if(location.hash.startsWith('#doc=')){const initial=location.hash;history.replaceState(null,'',location.pathname+location.search);route();history.replaceState(null,'',location.pathname+location.search+initial);}route();window.addEventListener('hashchange',route);
    const bind=(id,event,handler)=>{const element=$(id);if(element)element.addEventListener(event,handler);};
    bind('search','input',()=>{searchCategory='';searchShown=25;radarPage=1;renderGlobalSearch();renderRecords();renderAgenda();renderPurchases();renderSearchMeta();updateURL();});
    bind('search','keydown',ev=>{if(ev.key==='Enter'&&!['radar','buscar'].includes(view)&&$('search').value.trim()){const target=new URL('../buscar/',location.href);target.searchParams.set('q',$('search').value.trim());location.assign(target.href);}});
    bind('category','change',e=>{radarPage=1;selectedCategory=e.target.value;updateTopics();renderRecords();updateURL();});
    bind('industry','change',e=>{radarPage=1;selectedIndustry=e.target.value;renderRecords();renderPurchases();updateURL();});
    bind('record-type','change',()=>{radarPage=1;renderRecords();updateURL();});
    bind('date-from','change',()=>{radarPage=1;renderRecords();updateURL();});
    bind('date-to','change',()=>{radarPage=1;renderRecords();updateURL();});
    bind('clear-filters','click',()=>{radarPage=1;if($('search'))$('search').value='';if($('category'))$('category').value='';if($('industry'))$('industry').value='';if($('record-type'))$('record-type').value='';if($('date-from'))$('date-from').value='';if($('date-to'))$('date-to').value='';if($('record-org'))$('record-org').value='';selectedCategory='';selectedIndustry='';updateTopics();renderRecords();renderAgenda();renderPurchases();updateURL();});
    bind('download-filtered','click',downloadFilteredRecords);
    const mediaButton=$('radar-media');
    if(mediaButton){const mediaSelect=document.createElement('select');mediaSelect.setAttribute('aria-label','Tipo de fuente de prensa');mediaSelect.innerHTML='<option value="">Todas las fuentes no oficiales</option><option value="general">Prensa económica y política</option><option value="special">Especializada TIC y Telco</option><option value="guild">Gremios y sociedad civil</option>';mediaSelect.hidden=true;mediaButton.after(mediaSelect);mediaSelect.addEventListener('change',()=>{mediaFilter=mediaSelect.value;radarPage=1;renderRecords();});}
    for(const [id,scope] of [['radar-official','official'],['radar-media','media']])bind(id,'click',()=>{radarScope=scope;radarPage=1;for(const [i,v] of [['radar-official','official'],['radar-media','media']])if($(i))$(i).setAttribute('aria-pressed',String(v===scope));renderRecords();});
    bind('radar-sort','change',()=>{radarPage=1;renderRecords();});
    bind('download-json','click',()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(matchingRecords(),null,2)],{type:'application/json'}));a.download='techscope-radar.json';a.click();URL.revokeObjectURL(a.href);});
    bind('map-service','change',()=>{renderMap();renderRegions();});
    bind('map-level','change',renderMap);bind('territory-region','change',renderMap);
    bind('purchase-search','input',renderPurchases);bind('purchase-status','change',renderPurchases);bind('purchase-region','change',renderPurchases);
    bind('source-catalog-search','input',renderSourceCatalog);bind('source-catalog-class','change',renderSourceCatalog);
    const params=new URLSearchParams(location.search);
    if(params.get('scope')==='media'){radarScope='media';mediaSelect.hidden=false;mediaFilter=['general','special','guild'].includes(params.get('group'))?params.get('group'):'';mediaSelect.value=mediaFilter;$('radar-official').setAttribute('aria-pressed','false');$('radar-media').setAttribute('aria-pressed','true');}
    if(params.has('q'))$('search').value=params.get('q');for(const [k,id] of [['org','record-org'],['from','date-from'],['to','date-to'],['type','record-type']])if(params.has(k)&&$(id))$(id).value=k==='org'?canonicalOrg(params.get(k)):params.get(k);
    if(params.has('category')){$('category').value=params.get('category');selectedCategory=params.get('category');updateTopics();}
    if(params.has('industry')){$('industry').value=params.get('industry');selectedIndustry=params.get('industry');}
    renderRecords();renderAgenda();renderPurchases();renderSearchMeta();renderGlobalSearch();
  }
  new MutationObserver(()=>{if(chart?.canvas && !chart.canvas.closest("[data-view]")?.hidden){const selected=(statistics.indicators||[]).find(x=>x.title===chart.data.datasets[0]?.label);if(selected)drawChart(selected.id);}}).observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  init();
})();
