(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const normalize = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmtDate = (v) => {
    if (!v) return 'Fecha no declarada';
    const raw=String(v), normalizedDate=/^\d{4}-\d{2}-\d{2}$/.test(raw)?`${raw}T12:00:00Z`:/^\d{4}-\d{2}$/.test(raw)?`${raw}-15T12:00:00Z`:raw;
    const d = new Date(normalizedDate);
    if (Number.isNaN(d.getTime())) return esc(v);
    return new Intl.DateTimeFormat('es-CL', { timeZone:'America/Santiago', day:'2-digit', month:'short', year:'numeric' }).format(d);
  };
  const fmtNum = (v, digits=0) => v == null || Number.isNaN(Number(v)) ? '—' : new Intl.NumberFormat('es-CL', { maximumFractionDigits:digits }).format(Number(v));
  const csvCell = (value) => { const text=String(value??'');const safe=/^[=+\-@]/.test(text.trimStart())?`'${text}`:text;return `"${safe.replaceAll('"','""')}"`; };
  const labelType = (v) => ({ norma:'Norma', proyecto:'Proyecto legislativo', noticia:'Noticia / comunicado', evento:'Agenda', consulta:'Consulta pública', estadistica:'Estadística', licitacion:'Licitación' }[v] || 'Documento');
  let records = [], sources = [], sourceCatalog = [], taxonomy = { categories:[], industry_presets:[] }, status = {};
  let statistics = { indicators:[], territories:{regions:[],communes:[]} }, purchases = [], events = [];
  let selectedCategory = '', selectedIndustry = '', chart = null, map = null, mapLayer = null;

  async function getJSON(path, fallback) {
    try { const r = await fetch(path, { cache:'no-store' }); if (!r.ok) throw new Error(String(r.status)); return await r.json(); }
    catch (_) { return fallback; }
  }
  function updateURL() {
    const p = new URLSearchParams(location.search);
    const values = {q:$('search').value.trim(),category:$('category').value,industry:$('industry').value};
    for (const [key,value] of Object.entries(values)) value ? p.set(key,value) : p.delete(key);
    history.replaceState(null,'',`${location.pathname}${p.size ? `?${p}` : ''}${location.hash}`);
  }
  function setStatus() {
    const rows = status.sources || [];
    const staleSources = rows.some(s => {
      if (!s.last_success_at) return true;
      const ageHours = (Date.now() - new Date(s.last_success_at).getTime()) / 3600000;
      return ageHours > Math.max(2 * Number(s.frequency_hours || 24), 6);
    });
    const state = status.overall === 'ok' && staleSources ? 'stale' : (status.overall || 'not_run');
    const names = { ok:'Captura completada', partial:'Cobertura parcial', failed:'Captura con fallos', stale:'Datos antiguos', not_run:'Aún sin captura' };
    $('overall-state').textContent = names[state] || 'Estado de captura';
    $('updated-at').textContent = status.generated_at ? `Último intento: ${fmtDate(status.generated_at)} · ${status.timezone || 'America/Santiago'}` : 'Aún no se ha ejecutado una captura en este repositorio.';
    const banner = $('build-state');
    if (state === 'not_run') banner.textContent = 'Versión preparada: no se ha ejecutado aún la primera captura. Esto no significa que las fuentes estén vacías.';
    else if (state === 'ok') banner.textContent = `Última ejecución: ${fmtDate(status.generated_at)}. Fuentes activas consultadas dentro de sus frecuencias configuradas.`;
    else if (state === 'stale') banner.textContent = 'Cobertura desactualizada: una o más fuentes superan la frecuencia prevista. Revisa el estado individual antes de interpretar una ventana sin novedades.';
    else banner.textContent = `Cobertura parcial: revisa el estado individual y las fuentes que requieren configuración antes de interpretar una ventana sin novedades.`;
  }
  function renderTopics() {
    const list = $('topic-list'), select = $('category'), industry = $('industry');
    list.replaceChildren();
    for (const c of (taxonomy.categories || [])) {
      const name = c.name || c.id, tags = (c.tags || []).slice(0, 3).join(' · ');
      const b = document.createElement('button'); b.type = 'button'; b.className = 'topic-button'; b.dataset.category = c.id;
      b.innerHTML = `<strong>${esc(name)}</strong><small>${esc(tags)}</small>`;
      b.addEventListener('click', () => { selectedCategory = selectedCategory === c.id ? '' : c.id; select.value = selectedCategory; updateTopics(); renderRecords(); updateURL(); document.querySelector('#novedades').scrollIntoView({behavior:'smooth'}); });
      list.appendChild(b);
      const opt = document.createElement('option'); opt.value = c.id; opt.textContent = name; select.appendChild(opt);
    }
    for (const item of taxonomy.industry_presets || []) {
      const opt = document.createElement('option'); opt.value = item.key || item.url_key || normalize(item.name).replace(/\s+/g,'-'); opt.textContent = item.name; industry.appendChild(opt);
    }
    updateTopics();
  }
  function updateTopics() { document.querySelectorAll('.topic-button').forEach(b => b.classList.toggle('selected', b.dataset.category === selectedCategory)); }
  function currentIndustry() { return (taxonomy.industry_presets || []).find(x => (x.key || x.url_key) === $('industry').value); }
  function searchTerm() { return normalize($('search').value.trim()); }
  function matchingRecords() {
    const q = searchTerm(), cat = $('category').value, type = $('record-type').value;
    const industry = currentIndustry(), industryCats = (industry?.categories || []).filter(x => String(x).startsWith('c'));
    const from = $('date-from').value, to = $('date-to').value;
    return records.filter(r => {
      const hay = normalize([r.title,r.summary,r.organization,(r.tags||[]).join(' '),r.bulletin,r.cve,r.procurement_code].join(' '));
      const date = (r.published_at || r.first_seen_at || '').slice(0,10);
      return (!q || hay.includes(q)) && (!cat || (r.category_ids||[]).includes(cat)) && (!industryCats.length || (r.category_ids||[]).some(c => industryCats.includes(c))) && (!type || r.record_type === type) && (!from || date >= from) && (!to || date <= to);
    }).sort((a,b) => String(b.published_at || b.first_seen_at || '').localeCompare(String(a.published_at || a.first_seen_at || '')));
  }
  function renderRecords() {
    const matches = matchingRecords();
    $('result-count').textContent = `${matches.length} registro${matches.length === 1 ? '' : 's'} · selecciona la fuente original para verificar el detalle.`;
    const list = $('record-list'); list.replaceChildren();
    if (!matches.length) {
      const p = document.createElement('p'); p.className='empty-state';
      p.textContent = records.length ? 'No hay registros que coincidan con estos filtros.' : 'Los registros aparecerán tras la primera ejecución de los conectores.';
      list.appendChild(p); return;
    }
    for (const r of matches.slice(0,150)) {
      const card = document.createElement('article'); card.className='record-card';
      const tags = (r.tags||[]).slice(0,4).map(t=>`<span class="tag">${esc(t)}</span>`).join('');
      card.innerHTML = `<div class="record-date">${fmtDate(r.published_at || r.first_seen_at)}</div><div><span class="record-type">${esc(labelType(r.record_type))}</span><h3 class="record-title"><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.title)}</a></h3><p class="record-summary">${esc(r.summary || 'Sin descripción breve en la fuente.')}</p><div class="record-meta"><span>${esc(r.organization || 'Organismo no identificado')}</span>${r.bulletin ? `<span>Boletín ${esc(r.bulletin)}</span>`:''}${r.status ? `<span>${esc(r.status)}</span>`:''}${r.event_date ? `<span>Sesión ${fmtDate(r.event_date)}${r.start_time ? ` · ${esc(r.start_time)}` : ''}</span>`:''}${tags}</div></div><a class="record-source" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">Fuente original ↗</a>`;
      list.appendChild(card);
    }
  }
  function downloadFilteredRecords() {
    const fields=['id','published_at','record_type','title','organization','bulletin','status','summary','url'];
    const rows=[fields,...matchingRecords().map(r=>fields.map(field=>r[field]??''))];
    const csv=rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
    const link=document.createElement('a');link.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));link.download=`techscope-seleccion-${new Date().toISOString().slice(0,10)}.csv`;link.click();URL.revokeObjectURL(link.href);
  }
  function renderSources() {
    const target = $('source-list'); target.replaceChildren();
    const rows = status.sources || [];
    if (!rows.length) { target.innerHTML='<p class="empty-state">Las fuentes aún no se han consultado desde este repositorio.</p>'; return; }
    for (const s of rows) {
      const row = document.createElement('div'); row.className='source-row';
      const ageHours = s.last_success_at ? (Date.now() - new Date(s.last_success_at).getTime()) / 3600000 : Infinity;
      const isStale = ageHours > Math.max(2 * Number(s.frequency_hours || 24), 6);
      const label = s.status === 'error' ? 'error' : (s.status === 'unconfigured' ? 'requiere clave' : (!s.last_success_at ? 'sin captura' : (isStale ? 'desactualizada' : 'correcta')));
      const stateClass = label === 'correcta' ? 'ok' : (label === 'error' ? 'error' : '');
      row.innerHTML = `<span class="source-dot ${stateClass}" aria-hidden="true"></span><span>${esc(s.name)}<small>Intento: ${fmtDate(s.last_attempt_at)} · Último éxito: ${fmtDate(s.last_success_at)} · ${fmtNum(s.items_seen || 0)} elementos</small>${s.error ? `<small>${esc(s.error)}</small>`:''}</span><span class="source-status">${esc(label)}</span>`;
      target.appendChild(row);
    }
  }
  function renderSourceCatalog() {
    const q=normalize($('source-catalog-search').value), klass=$('source-catalog-class').value;
    const rows=sourceCatalog.filter(s=>{
      const hay=normalize([s.name,s.category,s.detail,s.format,s.cadence,s.historical,s.granularity,s.method,s.access,s.restrictions].join(' '));
      return (!q||hay.includes(q))&&(!klass||s.automation_class===klass);
    });
    $('source-catalog-list').innerHTML=rows.length?rows.map(s=>`<tr><td><span class="class-badge class-${esc(s.automation_class)}">${esc(s.automation_class)}</span><small>${esc(s.priority||'')}</small></td><td><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)} ↗</a><small>${esc(s.category||'')} · verificada ${esc(s.checked||'')}</small><p>${esc(s.detail||'')}</p></td><td>${esc(s.format||'No declarado')}<p>${esc(s.granularity||'')}</p></td><td>${esc(s.cadence||'Sin frecuencia declarada')}<p>${esc(s.historical||'')}</p></td><td>${esc(s.method||'')}<p>${esc(s.access||'')}</p></td><td>${esc(s.restrictions||'')}</td></tr>`).join(''):'<tr><td colspan="6">No hay fuentes que coincidan con el filtro.</td></tr>';
  }
  function renderWeekly(weekly) {
    const target = $('weekly-list'); target.replaceChildren();
    if (weekly.generated_at) $('weekly-meta').textContent = `Actualizado ${fmtDate(weekly.generated_at)} · ${weekly.coverage || 'cobertura no declarada'} · ventana de siete días.`;
    if (!weekly.items || !weekly.items.length) {
      const p = document.createElement('p'); p.className='empty-state'; p.textContent = weekly.message || 'Aún no hay novedades semanales registradas.'; target.appendChild(p); return;
    }
    for (const r of weekly.items.slice(0,8)) {
      const card = document.createElement('article'); card.className='weekly-card';
      card.innerHTML = `<div class="weekly-meta">${fmtDate(r.published_at || r.last_change_at)} · ${esc(r.organization || 'Fuente institucional')}</div><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.title)}</a><p>${esc(r.summary || 'Consulta el documento original para ver el detalle.')}</p>`;
      target.appendChild(card);
    }
  }
  function renderReports(items) {
    const target = $('report-list'); target.replaceChildren();
    if (!items.length) { target.innerHTML='<p class="empty-state">Aún no hay reportes generados.</p>'; return; }
    for (const r of items.slice(0,12)) {
      const card = document.createElement('article'); card.className='report-card';
      card.innerHTML = `<strong>${esc(r.title || r.kind)}</strong><small>${fmtDate(r.generated_at)} · ${esc(r.coverage || 'Cobertura no declarada')} · ${fmtNum(r.item_count || 0)} novedades</small><div class="report-links"><a href="${esc(r.markdown_url)}">Markdown</a>${r.html_url ? ` · <a href="${esc(r.html_url)}">HTML</a>`:''}${r.text_url ? ` · <a href="${esc(r.text_url)}">Texto</a>`:''}${r.csv_url ? ` · <a href="${esc(r.csv_url)}">CSV</a>`:''}</div>${r.text_url ? `<button class="copy-report quiet-button" type="button" data-url="${esc(r.text_url)}">Copiar texto</button>`:''}`;
      target.appendChild(card);
    }
    target.querySelectorAll('.copy-report').forEach(button => button.addEventListener('click', async () => {
      try { const response = await fetch(button.dataset.url); if (!response.ok) throw new Error(); const text = await response.text(); await navigator.clipboard.writeText(text); button.textContent = 'Copiado'; }
      catch (_) { button.textContent = 'Abre el archivo de texto'; }
    }));
  }
  function latestIndicator(indicator) { return (indicator?.observations || []).filter(x=>x.value!=null).slice(-1)[0]; }
  function renderStatistics() {
    const indicators = statistics.indicators || [], select = $('indicator-select'); select.replaceChildren();
    for (const item of indicators) { const opt=document.createElement('option'); opt.value=item.id; opt.textContent=item.title; select.appendChild(opt); }
    if (!indicators.length) { select.innerHTML='<option value="">Sin series disponibles</option>'; $('indicator-note').textContent='No hay series cargadas desde los conectores.'; $('key-metrics').innerHTML='<p class="empty-state">Sin indicadores publicados.</p>'; return; }
    const current = indicators.find(x=>x.id===select.value) || indicators[0]; select.value=current.id;
    $('statistics-meta').textContent=`${indicators.length} series · datos con período y fuente identificados`;
    const cards = indicators.slice(0,3).map(item=>{const latest=latestIndicator(item);return `<article class="metric-card"><span>${esc(item.title)}</span><strong>${fmtNum(latest?.value,1)}</strong><small>${esc(item.unit||'unidad no declarada')} · ${esc(latest?.period||'sin período')}</small></article>`;}).join('');
    $('key-metrics').innerHTML=cards;
    select.onchange=()=>drawChart(select.value);
    $('download-series').onclick=()=>downloadSelectedSeries(select.value);
    drawChart(select.value);
    renderRegions();
  }
  function drawChart(id) {
    const item=(statistics.indicators||[]).find(x=>x.id===id); if(!item) return;
    const points=(item.observations||[]).filter(x=>x.value!=null);
    $('indicator-note').innerHTML=`${esc(item.source||'Fuente no declarada')} · ${esc(item.frequency||'frecuencia no declarada')} · ${esc(item.period_start||points[0]?.period||'')} a ${esc(item.period_end||points.at(-1)?.period||'')} · <a href="${esc(item.source_url||'#')}" target="_blank" rel="noopener noreferrer">Fuente original ↗</a>${item.snapshot ? ` · instantánea ${esc(item.as_of||'')}`:''}`;
    $('download-series').disabled=!points.length;
    if (!window.Chart) { $('indicator-note').textContent+=' · La biblioteca del gráfico no está disponible; usa la descarga CSV.'; return; }
    const ctx=$('statistics-chart');
    if(chart) chart.destroy();
    chart=new Chart(ctx,{type:'line',data:{labels:points.map(x=>x.period),datasets:[{label:item.title,data:points.map(x=>Number(x.value)),borderColor:'#087e83',backgroundColor:'rgba(8,126,131,.1)',borderWidth:2,pointRadius:0,pointHoverRadius:4,tension:.18,fill:true}]},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false},plugins:{legend:{display:false},tooltip:{callbacks:{label:(c)=>`${fmtNum(c.raw,1)} ${item.unit||''}`}}},scales:{x:{ticks:{maxTicksLimit:8,color:'#65747a'},grid:{display:false}},y:{beginAtZero:false,ticks:{color:'#65747a'},grid:{color:'#e5e9e6'}}}}});
  }
  function downloadSelectedSeries(id) {
    const item=(statistics.indicators||[]).find(x=>x.id===id); if(!item) return;
    const rows=[['period','value','unit','indicator','source'],...(item.observations||[]).map(x=>[x.period,x.value,item.unit,item.title,item.source])];
    const csv=rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));a.download=`${item.id}.csv`;a.click();URL.revokeObjectURL(a.href);
  }
  function territoryRows(level, service, regionCode='') {
    const dataset=statistics.territories||{};
    let rows=level==='commune'&&dataset.communes?.length?dataset.communes:dataset.regions||[];
    if(level==='commune'&&regionCode) rows=rows.filter(x=>String(x.region_code).padStart(2,'0')===regionCode);
    return rows.map(r=>({name:r.commune||r.region,code:r.territory_code||r.region_code,regionCode:String(r.region_code||r.territory_code||'').padStart(2,'0'),level:r.level||'region',yes:r.services?.[service]?.yes,total:r.services?.[service]?.total,pct:r.services?.[service]?.percent}));
  }
  function renderRegions() {
    const rows=(statistics.territories?.regions||[]).slice().sort((a,b)=>String(a.region).localeCompare(String(b.region),'es'));
    $('region-table').innerHTML=rows.length?rows.map(r=>`<tr><td>${esc(r.region||'')}</td><td>${r.services?.fixed?.percent==null?'—':`${fmtNum(r.services.fixed.percent,1)}%`}</td><td>${r.services?.mobile?.percent==null?'—':`${fmtNum(r.services.mobile.percent,1)}%`}</td><td>${r.services?.satellite?.percent==null?'—':`${fmtNum(r.services.satellite.percent,1)}%`}</td></tr>`).join(''):'<tr><td colspan="4">Sin datos regionales.</td></tr>';
    $('regional-meta').textContent=`${statistics.territories?.reference_period||'2024'} · INE · hogares que declaran el servicio`;
  }
  function pctColor(value) { if(value==null)return '#e5e9e6'; if(value<25)return '#d9eee9'; if(value<50)return '#a9d7cb'; if(value<75)return '#60a99a'; return '#24756e'; }
  function renderMap() {
    if(!window.L) { $('atlas-meta').textContent='La biblioteca de mapas no está disponible'; return; }
    const features=window.territoryGeo?.features||[];
    if(!map) {
      map=window.L.map('digital-map',{zoomControl:true,scrollWheelZoom:false,attributionControl:true}).setView([-35.5,-71],4);
      window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
    }
    if(mapLayer) { map.removeLayer(mapLayer); mapLayer=null; }
    if(!features.length) { $('atlas-meta').textContent='Esperando cartografía comunal de la fuente MOP'; $('map-note').textContent='El mapa se activa cuando el conector cartográfico haya guardado el conjunto de datos.'; return; }
    const level=$('map-level').value, service=$('map-service').value, regionCode=$('territory-region').value;
    const hasCommunes=(statistics.territories?.communes||[]).length>0;
    const useCommune=level==='commune'&&hasCommunes;
    const statsRows=territoryRows(useCommune?'commune':'region',service,regionCode);
    const lookup=new Map(statsRows.map(x=>[String(x.code).padStart(useCommune?5:2,'0'),x]));
    mapLayer=window.L.geoJSON({type:'FeatureCollection',features},{attribution:window.territoryGeo?.metadata?.attribution||'Cartografía MOP / IDE Chile',style:feature=>{
      const p=feature.properties||{}; const key=String(useCommune?p.cut_com:p.cut_reg).padStart(useCommune?5:2,'0'); const data=lookup.get(key);
      return {color:'#748985',weight:.55,fillColor:pctColor(data?.pct),fillOpacity:.78};
    },onEachFeature:(feature,layer)=>{
      const p=feature.properties||{}; const key=String(useCommune?p.cut_com:p.cut_reg).padStart(useCommune?5:2,'0'); const data=lookup.get(key);
      const name=useCommune?(p.comuna||data?.name):(p.region||data?.name);
      layer.bindTooltip(`${esc(name||'Territorio')} · ${data?.pct==null?'Sin dato':`${fmtNum(data.pct,1)}%`}`);
      layer.on('click',()=>{if(data) showTerritory(data);});
    }}).addTo(map);
    const bounds=mapLayer.getBounds(); if(bounds.isValid())map.fitBounds(bounds,{padding:[8,8]});
    $('atlas-meta').textContent=`${features.length} polígonos comunales · DPA 2018`;
    $('map-note').textContent=useCommune?'Datos comunales censales. Las comunas sin observación se muestran sin color.':(level==='commune'?'No hay desagregación comunal disponible; se muestra el dato regional correspondiente.':'Los polígonos comunales heredan el porcentaje regional del Censo 2024.');
    renderTerritoryTable();
  }
  function showTerritory(data) { $('map-note').textContent=`${data.name}: ${fmtNum(data.pct,1)}% de hogares (${fmtNum(data.yes)} de ${fmtNum(data.total)}). Período de referencia ${statistics.territories?.reference_period||'2024'}.`; }
  function renderTerritoryTable() {
    const level=$('map-level').value, service=$('map-service').value, regionCode=$('territory-region').value;
    const rows=territoryRows(level,service,regionCode).sort((a,b)=>(b.pct??-1)-(a.pct??-1));
    const visible=rows.slice(0,80);
    $('territory-table').innerHTML=visible.length?visible.map(r=>`<tr><td>${esc(r.name||'')}</td><td>${r.yes==null?'—':fmtNum(r.yes)}</td><td>${r.pct==null?'—':`${fmtNum(r.pct,1)}%`}</td></tr>`).join(''):'<tr><td colspan="3">Sin datos para este nivel territorial.</td></tr>';
  }
  function populateRegions() {
    const select=$('territory-region'), purchase=$('purchase-region');
    const regions=(statistics.territories?.regions||[]).slice().sort((a,b)=>String(a.region).localeCompare(String(b.region),'es'));
    for(const r of regions){const code=String(r.region_code||r.territory_code).padStart(2,'0');for(const target of [select,purchase]){const opt=document.createElement('option');opt.value=code;opt.textContent=r.region;target.appendChild(opt);}}
    const statusSelect=$('purchase-status');
    for(const value of [...new Set(purchases.map(x=>x.status).filter(Boolean))].sort()){const opt=document.createElement('option');opt.value=value;opt.textContent=value;statusSelect.appendChild(opt);}
  }
  function renderPurchases() {
    const query=normalize($('purchase-search').value), globalQuery=searchTerm(), statusFilter=$('purchase-status').value, regionFilter=$('purchase-region').value;
    const selectedRegion=(statistics.territories?.regions||[]).find(r=>String(r.region_code||r.territory_code).padStart(2,'0')===regionFilter)?.region;
    const industry=currentIndustry(), industryCats=(industry?.categories||[]).filter(x=>String(x).startsWith('c'));
    const rows=purchases.filter(r=>{
      const hay=normalize([r.title,r.summary,r.organization,r.procurement_code,r.buyer].join(' '));
      const region=String(r.territory_code||r.territory||'');
      return (!query||hay.includes(query))&&(!globalQuery||hay.includes(globalQuery))&&(!industryCats.length||(r.category_ids||[]).some(c=>industryCats.includes(c)))&&(!statusFilter||String(r.status||'')===statusFilter)&&(!regionFilter||normalize(region).includes(normalize(selectedRegion||regionFilter)));
    }).sort((a,b)=>String(b.published_at||'').localeCompare(String(a.published_at||'')));
    const body=$('purchase-table');
    const emptyMessage=purchases.length?'No hay licitaciones que coincidan con estos filtros.':'Sin licitaciones cargadas. Revisa si ChileCompra tiene configurado el ticket de API.';
    body.innerHTML=rows.length?rows.slice(0,150).map(r=>`<tr><td>${fmtDate(r.published_at)}</td><td><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.title)}</a><small>${esc(r.procurement_code||'')}</small></td><td>${esc(r.buyer||r.organization||'—')}</td><td>${esc(r.status||'—')}</td><td>${r.amount==null?'—':`${fmtNum(r.amount)} ${esc(r.currency||'')}`}</td></tr>`).join(''):`<tr><td colspan="5">${esc(emptyMessage)}</td></tr>`;
    $('purchases-meta').textContent=`${fmtNum(purchases.length)} licitaciones recopiladas · origen Mercado Público`;
  }
  function renderAgenda() {
    const q=searchTerm(), rows=events.filter(r=>!q||normalize([r.title,r.summary,r.organization].join(' ')).includes(q)).sort((a,b)=>String(a.event_date||'').localeCompare(String(b.event_date||'')));
    $('agenda-meta').textContent=`${rows.length} próximos eventos registrados`;
    const target=$('agenda-list');target.replaceChildren();
    if(!rows.length){target.innerHTML='<p class="empty-state">No hay sesiones tecnológicas próximas detectadas en las fuentes activas.</p>';return;}
    for(const event of rows.slice(0,12)){const card=document.createElement('article');card.className='agenda-card';card.innerHTML=`<time>${fmtDate(event.event_date)}${event.start_time?`<small>${esc(event.start_time)}</small>`:''}</time><div><span class="record-type">${esc(event.event_type|| (event.record_type==='consulta'?'Consulta pública':'Sesión institucional'))}</span><strong>${esc(event.title)}</strong><p>${esc(event.summary||'Acontecimiento institucional programado.')}</p><small>${esc(event.organization||'Cámara')} · ${esc(event.commission||'')}</small></div><a href="${esc(event.url)}" target="_blank" rel="noopener noreferrer">Fuente ↗</a>`;target.appendChild(card);}
  }
  function renderSearchMeta() {
    const q=searchTerm();
    if(!q)return;
    const matchingStats=(statistics.indicators||[]).filter(i=>normalize([i.title,i.source].join(' ')).includes(q));
    if(matchingStats.length) $('indicator-select').value=matchingStats[0].id,drawChart(matchingStats[0].id);
  }
  async function init() {
    const [r,s,t,st,reports,weekly,stats,geo,purchaseData,eventData,catalog] = await Promise.all([
      getJSON('data/records.json', []),getJSON('data/sources.json', []),getJSON('data/taxonomy.json', {categories:[],industry_presets:[]}),getJSON('data/source_status.json', {overall:'not_run',sources:[]}),getJSON('reportes/index.json', []),getJSON('data/weekly.json', {items:[],message:'Los destaques se completarán tras la primera captura y el primer reporte semanal.'}),getJSON('data/statistics.json',{indicators:[],territories:{regions:[],communes:[]}}),getJSON('data/territories.geojson',{type:'FeatureCollection',features:[]}),getJSON('data/purchases.json',{items:[]}),getJSON('data/events.json',{items:[]}),getJSON('data/source-catalog.json',{items:[]})
    ]);
    records=r;sources=s;taxonomy=t;status=st;statistics=stats;window.territoryGeo=geo;purchases=purchaseData.items||[];events=eventData.items||[];sourceCatalog=catalog.items||[];
    setStatus();renderTopics();renderRecords();renderSources();renderSourceCatalog();renderReports(reports);renderWeekly(weekly);renderStatistics();populateRegions();renderMap();renderPurchases();renderAgenda();
    $('search').addEventListener('input',()=>{renderRecords();renderAgenda();renderPurchases();renderSearchMeta();updateURL();});
    $('category').addEventListener('change',e=>{selectedCategory=e.target.value;updateTopics();renderRecords();updateURL();});
    $('industry').addEventListener('change',e=>{selectedIndustry=e.target.value;renderRecords();renderPurchases();updateURL();});
    $('record-type').addEventListener('change',renderRecords);$('date-from').addEventListener('change',renderRecords);$('date-to').addEventListener('change',renderRecords);
    $('clear-filters').addEventListener('click',()=>{$('search').value='';$('category').value='';$('industry').value='';$('record-type').value='';$('date-from').value='';$('date-to').value='';selectedCategory='';selectedIndustry='';updateTopics();renderRecords();renderAgenda();updateURL();});
    $('download-filtered').addEventListener('click',downloadFilteredRecords);
    $('map-service').addEventListener('change',()=>{renderMap();renderRegions();});$('map-level').addEventListener('change',renderMap);$('territory-region').addEventListener('change',renderMap);
    $('purchase-search').addEventListener('input',renderPurchases);$('purchase-status').addEventListener('change',renderPurchases);$('purchase-region').addEventListener('change',renderPurchases);
    $('source-catalog-search').addEventListener('input',renderSourceCatalog);$('source-catalog-class').addEventListener('change',renderSourceCatalog);
    const params=new URLSearchParams(location.search);
    if(params.has('q'))$('search').value=params.get('q');
    if(params.has('category')){$('category').value=params.get('category');selectedCategory=params.get('category');updateTopics();}
    if(params.has('industry')){$('industry').value=params.get('industry');selectedIndustry=params.get('industry');}
    renderRecords();renderAgenda();renderSearchMeta();
  }
  init();
})();
