(()=>{const groups=()=>[...document.querySelectorAll('.unified-nav details')];document.addEventListener('toggle',e=>{const g=e.target;if(g.matches?.('.unified-nav details')&&g.open)groups().forEach(o=>{if(o!==g)o.open=false})},true);document.addEventListener('click',e=>{if(!e.target.closest('.unified-nav'))groups().forEach(g=>g.open=false)});document.addEventListener('keydown',e=>{if(e.key==='Escape'){const g=groups().find(g=>g.open);if(g){g.open=false;g.querySelector('summary').focus()}}});})();

(()=>{'use strict';
const script=document.currentScript,root=new URL('../',script.src),url=p=>new URL(p,root).href;
const e=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fold=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const safe=s=>{if(!s)return '#';try{let u=new URL(s,root);return ['https:','http:'].includes(u.protocol)?u.href:'#'}catch{return '#'}};
const day=v=>{if(!v)return '';if(/^\d{4}-\d\d-\d\d$/.test(v))return v;const d=new Date(v);return isNaN(d)?'':new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit'}).format(d)};
const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date()), dateLabel=v=>{if(!v)return 'Sin fecha confirmada';const raw=String(v);const monthOnly=/^(\d{4})-(\d{2})$/.exec(raw);const iso=monthOnly?raw:day(v);if(!iso)return 'Sin fecha confirmada';const parts=iso.split('-');const date=monthOnly?new Date(monthOnly[1]+'-'+monthOnly[2]+'-15T12:00:00Z'):new Date(iso+'T12:00:00Z');const label=new Intl.DateTimeFormat('es-CL',{day:monthOnly?undefined:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(date).replace(/\./g,'');if(/[T ]\d{2}:\d{2}/.test(raw)){const stamp=new Date(raw);if(!Number.isNaN(stamp.getTime()))return label+', '+new Intl.DateTimeFormat('es-CL',{timeZone:'America/Santiago',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(stamp)+' h de Chile'}return label};
const fmt=new Intl.NumberFormat('es-CL');
const compressedPaths=new Set(['records','search-index','statistics','sector-intelligence','oiv-register','digital-inclusion'].map(n=>'data/'+n+'.json'));
const read=async p=>{const target=new URL(url(p));const fresh=new URL(location.href).searchParams.get('actualizar');if(fresh)target.searchParams.set('actualizar',fresh);if(compressedPaths.has(p)&&typeof DecompressionStream==='function'){try{const packed=new URL(target);packed.pathname+='.gz';const r=await fetch(packed.href,{cache:'no-store'});if(r.ok&&r.body)return await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).json()}catch(e){/* canonical JSON fallback */}}const r=await fetch(target.href,{cache:'no-store'});if(!r.ok)throw Error(p+' '+r.status);return r.json()};
const cache={};function load(p){return cache[p]??=((window.TechScopeReadJSON?window.TechScopeReadJSON(p):read(p)).catch(err=>{delete cache[p];throw err}))}
const list=x=>Array.isArray(x)?x:x?.items||[];
const id=x=>String(x.id||x.bulletin||x.instrument_number||x.url||x.title), org=x=>x.organization||x.authority||x.source||'Fuente no identificada';
const title=x=>{let raw=String(x?.title||x?.name||'Documento');const letters=[...raw].filter(c=>/\p{L}/u.test(c));if(letters.length>=12&&letters.filter(c=>c===c.toUpperCase()&&c!==c.toLowerCase()).length/letters.length>=.78){raw=raw.toLocaleLowerCase('es-CL');raw=raw.charAt(0).toLocaleUpperCase('es-CL')+raw.slice(1);for(const acronym of ['N°','NCG','CMF','FNE','TDLC','SUBTEL','ISP','ANCI','S.A.','SpA'])raw=raw.split(acronym.toLocaleLowerCase('es-CL')).join(acronym);}return raw};
const publication=x=>x.published_at||x.publication_date||'';
const isCgr=x=>/contralor|^cgr$/.test(fold(org(x)+' '+(x.source_id||'')))&&/dictamen|jurisprudencia/.test(fold(title(x)+' '+x.record_type));
const media=x=>/^(press-|guild-|pisapapeles)/.test(x.source_id||'');
const norm=x=>x.record_type==='norma'||!!x.instrument_number;
const lawKey=x=>{const n=String(x.instrument_number||'').trim();if(/^ley(?: modificatoria)?$/i.test(String(x.instrument_type||''))&&/^\d{2}[.\s]?\d{3}$/.test(n))return 'ley-'+n.replace(/\D/g,'');if(x.record_type!=='norma')return '';const m=title(x).match(/^\s*ley\s*(?:n[úu]mero|n[°º.]|nro\.?)?\s*(\d{2}[.\s]?\d{3})/i);return m?'ley-'+m[1].replace(/\D/g,''):''};
function unique(items,key=x=>lawKey(x)||(x.record_type==='alerta'?id(x):'')||((x.record_type==='evento'||x.event_date)?id(x):fold(title(x)).replace(/\W+/g,' ').trim()+'|'+String(publication(x)||x.document_date||''))){const seen=new Set();return items.filter(x=>{let k=key(x);if(!k||seen.has(k))return false;seen.add(k);return true})}
const link=(label,path)=>'<a href="'+e(safe(path))+'">'+e(label)+'</a>';
function cards(items,empty='No hay registros confirmados para este período.',limit=4){return items.length?items.slice(0,limit).map(x=>card(x)).join(''):'<p class="ts-empty">'+e(empty)+'</p>'}
const recordsById=new Map();
const types={norma:['Norma','norma'],dictamen:['Dictamen','dictamen'],proyecto:['Proyecto legislativo','proyecto'],consulta:['Consulta pública','consulta'],alerta:['Alerta técnica','alerta'],noticia:['Noticia','noticia'],evento:['Sesión / evento','evento'],licitacion:['Compra pública','licitacion']};
function typeBadge(x){const [label,key]=media(x)?['Prensa','prensa']:(types[x.record_type||(x.instrument_number?'norma':x.kind?'evento':'documento')]||['Documento','documento']);return '<span class="ts-type ts-type-'+key+'">'+label+'</span>'}
function card(x){recordsById.set(id(x),x);const raw=String(x.summary||'').trim();return '<article class="ts-item">'+typeBadge(x)+'<div class="ts-meta">'+e(org(x))+' · '+e(dateLabel(publication(x)||x.document_date||x.event_date||x.date))+'</div><h3>'+link(title(x),x.detail_url||x.url)+'</h3>'+(raw.length>12?'<p>'+e(raw.slice(0,360))+'</p>':'')+'</article>'}
function compact(items,empty,limit=4){return items.length?'<ul class="ts-list">'+items.slice(0,limit).map(x=>'<li>'+typeBadge(x)+'<span class="ts-meta">'+e(org(x))+' · '+e(dateLabel(publication(x)||x.document_date||x.event_date||x.date))+(x.document_date&&!publication(x)?' · Fecha del documento':'')+'</span>'+link(title(x),x.url||x.detail_url)+(x.status?'<small>'+e(x.status)+'</small>':'')+'</li>').join('')+'</ul>':'<p class="ts-empty">'+e(empty)+'</p>'}
function section(name,body,href,label='Ver más'){return '<article class="ts-module"><header><h2>'+e(name)+'</h2>'+link(label,href)+'</header>'+body+'</article>'}
function countDays(d){return Math.round((Date.parse(d+'T00:00:00Z')-Date.parse(today+'T00:00:00Z'))/86400000)}
function calendarItem(x){let n=countDays(x.date),when=n===0?'Hoy':n+' días';recordsById.set(id(x),x);return '<li><span class="ts-meta">'+e(org(x))+' · '+e(dateLabel(x.date))+' · '+e(x.kind)+'</span>'+link(title(x),x.url)+'<small class="'+(n<=7?'ts-urgent':'')+'">'+e(when)+'</small><button type="button" class="quiet-button ts-ics" data-ts-ics="'+e(id(x))+'">Agregar a calendario (.ics)</button></li>'}
function makeSearch(){
 const dialog=document.createElement('dialog');dialog.className='ts-dialog ts-search-pro';dialog.setAttribute('aria-labelledby','ts-search-title');dialog.innerHTML='<form method="dialog"><button class="ts-close" aria-label="Cerrar">×</button></form><h2 id="ts-search-title">Buscar en TechScope</h2><p class="ts-search-intro">Busca leyes, dictámenes, proyectos y noticias por número o materia.</p><input type="search" placeholder="Ley, organismo, tema, boletín…" aria-label="Buscar documentos"><div class="ts-chips"><button data-q="21.719">Datos personales</button><button data-q="ANCI">Ciberseguridad</button><button data-q="5G">5G</button><button data-q="Contraloría">Contraloría</button></div><div class="ts-search-filter"><label>Tipo de documento <select aria-label="Filtrar resultados por tipo"><option value="">Todos</option><option value="norma">Normas</option><option value="dictamen">Dictámenes</option><option value="proyecto">Proyectos</option><option value="consulta">Consultas</option><option value="alerta">Alertas</option><option value="noticia">Noticias</option><option value="evento">Eventos</option></select></label></div><div class="ts-search-results" aria-live="polite"></div>';document.body.append(dialog);
 const input=dialog.querySelector('input'),results=dialog.querySelector('.ts-search-results'),typeFilter=dialog.querySelector('select');let index=null,opener=null;dialog.querySelector('.ts-close').onclick=ev=>{ev.preventDefault();dialog.close()};dialog.addEventListener('keydown',ev=>{if(ev.key==='Escape'){ev.preventDefault();ev.stopPropagation();dialog.close()}},true);

 const aliases={'anci':['21.663','ciberseguridad'],'datos personales':['21.719','21.855','privacidad'],'5g':['subtel','espectro'],'contraloria':['cgr','dictamen'],'ia':['inteligencia artificial'],'oiv':['operadores de importancia vital'],'data center':['centro de datos']};
 const words=s=>fold(s).match(/[a-z0-9]+/g)||[];
 const dist=(a,b)=>{if(Math.abs(a.length-b.length)>2)return 3;let prev=Array.from({length:b.length+1},(_,i)=>i);for(let i=1;i<=a.length;i++){let next=[i];for(let j=1;j<=b.length;j++)next[j]=Math.min(next[j-1]+1,prev[j]+1,prev[j-1]+(a[i-1]===b[j-1]?0:1));prev=next}return prev[b.length]};
 function groupIndex(rows){const byKey=new Map();for(const x of unique(rows,y=>id(y))){const law=lawKey(x),date=publication(x)||x.document_date||'',bulletin=String(x.bulletin||'').replace(/[.\s]/g,''),project=x.record_type==='proyecto'&&/^\d+-\d+$/.test(bulletin)&&['camara-open-data','senado-tramitacion'].includes(x.source_id)?'project:'+bulletin+'|'+fold(title(x)).replace(/[^a-z0-9]+/g,' ').trim():'',k=law||project||((x.record_type==='norma'||x.record_type==='dictamen')&&x.url?'official:'+safe(x.url)+'|'+fold(title(x))+'|'+date:'id:'+id(x));const old=byKey.get(k);if(!old){byKey.set(k,{...x,alternates:[]});continue}old.alternates.push({title:org(x)+' · '+title(x),url:x.detail_url||x.url});if(x.detail_url&&!old.detail_url)old.detail_url=x.detail_url;old.summary=[old.summary,x.summary,title(x)].filter(Boolean).join(' ')}return [...byKey.values()]}
const searchable=x=>{const t=fold(title(x)),h=fold([t,org(x),x.summary,x.instrument_number,x.bulletin,x.kind,x.status,(x.tags||[]).join(' ')].join(' '));return {x,t,h,w:[...new Set(words(h))]}};
 const search=()=>{const q=fold(input.value.trim());if(!q){results.innerHTML='<p>Escribe para buscar en el archivo documental.</p>';return}if(!index){results.textContent='Consultando índice…';return}const qs=words(q),terms=[q,...(aliases[q]||[])];let ranked=index.filter(({x})=>!typeFilter.value||(x.record_type||(x.instrument_number?'norma':x.kind?'evento':'documento'))===typeFilter.value).map(({x,t,h,w})=>{let score=terms.reduce((s,k,i)=>s+(t.includes(k)?(i?4:24):h.includes(k)?(i?2:10):0),0);const digits=q.replace(/[^0-9]/g,'');if(/^([0-9.\s-]+|ley\s+[0-9.\s-]+)$/.test(q)&&digits.length>=4){if(lawKey(x)==='ley-'+digits)score+=100;else if([x.instrument_number,x.bulletin,title(x)].some(v=>String(v||'').replace(/[^0-9]/g,'').includes(digits)))score+=25;}const exact=qs.length&&qs.every(k=>h.includes(k));if(exact)score+=5;let fuzzy=false;if(!score&&qs.length&&qs.every(k=>h.includes(k)||(k.length>=5&&w.some(v=>v.length>=4&&dist(k,v)<=(k.length>=8?2:1))))){score=1;fuzzy=true}return {x,score,fuzzy}}).filter(x=>x.score).sort((a,b)=>b.score-a.score||String(publication(b.x)).localeCompare(String(publication(a.x))));results.innerHTML='<div class="ts-search-count"><strong>'+ranked.length+' coincidencias</strong><small>Mostrando '+Math.min(ranked.length,30)+' resultados</small></div>'+(ranked.length?'<ul class="ts-search-list">'+ranked.slice(0,30).map(({x,fuzzy})=>'<li>'+typeBadge(x)+'<a href="'+e(safe(x.detail_url||x.url))+'">'+e(title(x))+'</a><small>'+e(org(x))+' · '+e(dateLabel(publication(x)||x.document_date||x.date||x.event_date))+(fuzzy?' · Coincidencia aproximada':'')+'</small>'+(x.alternates?.length?'<details class="ts-alternates"><summary>Otras referencias del mismo instrumento ('+x.alternates.length+')</summary>'+x.alternates.map(y=>link(y.title,y.url)).join('')+'</details>':'')+'</li>').join('')+'</ul>':'<p class="ts-empty">No hay coincidencias. Prueba otro término o quita el filtro.</p>')+'<div class="ts-search-footer">'+link('Abrir buscador completo',url('buscar/?q='+encodeURIComponent(input.value)))+'</div>'};
 const open=async()=>{if(!dialog.open){opener=document.activeElement;dialog.showModal()}input.focus();if(!index){try{let [a,b,c,d]=await Promise.all([load('data/search-index.json').catch(()=>load('data/records.json')),load('data/regulatory-library.json').catch(()=>[]),load('data/regulatory-calendar.json').catch(()=>[]),load('data/pipeline_normativo.json').catch(()=>[])]);index=groupIndex([...list(b),...list(a),...list(c),...list(d)]).map(searchable);search()}catch{results.textContent='No fue posible consultar el archivo.'}}};
 let timer;input.oninput=()=>{clearTimeout(timer);timer=setTimeout(search,100)};typeFilter.onchange=search;dialog.addEventListener('close',()=>opener?.focus());dialog.addEventListener('click',ev=>{if(ev.target===dialog){const r=dialog.getBoundingClientRect();if(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom)dialog.close()}});dialog.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>{input.value=b.dataset.q;search()});
 document.addEventListener('keydown',ev=>{if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k'){ev.preventDefault();open()}});
 return open;
}
function setupAccessibility(){
 const main=document.querySelector('main');if(main){main.id=main.id||'main';main.tabIndex=-1;let skip=document.querySelector('.skip-link');if(!skip){skip=document.createElement('a');skip.className='skip-link';skip.textContent='Saltar al contenido';document.body.prepend(skip)}skip.href=location.pathname+location.search+'#'+main.id;skip.addEventListener('click',ev=>{ev.preventDefault();main.focus({preventScroll:true});main.scrollIntoView({block:'start'})})}
 document.querySelectorAll('main table').forEach(t=>{t.querySelectorAll('thead th').forEach(h=>h.scope='col');const wrap=t.closest('.table-scroll');if(wrap&&!wrap.hasAttribute('tabindex')){wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Tabla desplazable')}});
 const header=document.querySelector('.header-row');if(!header)return;
 const theme=document.createElement('button');theme.type='button';theme.className='quiet-button theme-toggle';let stored;try{stored=localStorage.getItem('techscope-theme')}catch{};const mq=matchMedia('(prefers-color-scheme: dark)');let choice=stored==='dark'||stored==='light'?stored:null;
 const apply=()=>{const dark=(choice||'dark')==='dark';document.documentElement.dataset.theme=dark?'dark':'light';theme.textContent=dark?'☀ Claro':'☾ Oscuro';theme.setAttribute('aria-pressed',String(dark));theme.setAttribute('aria-label',dark?'Activar modo claro':'Activar modo oscuro')};
 theme.onclick=()=>{choice=document.documentElement.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('techscope-theme',choice)}catch{}apply()};mq.addEventListener('change',()=>{if(!choice)apply()});apply();
 const footer=document.querySelector('footer');if(footer)footer.append(theme);else theme.hidden=true;
}
function setupHeader(){
 const header=document.querySelector('.site-header .header-row');if(!header)return;
 const open=makeSearch(),nav=document.querySelector('.unified-nav');
 const brand=header.querySelector('.brand');if(brand){brand.setAttribute('aria-label','TechScope Chile — inicio');const strong=brand.querySelector('strong'),small=brand.querySelector('small');if(strong)strong.textContent='techscope.';if(small)small.textContent='Inteligencia digital de Chile';}
 if(nav){
  const groups=[...nav.querySelectorAll(':scope > details')],home=nav.querySelector(':scope > a');
  const find=pattern=>groups.find(g=>pattern.test(fold(g.querySelector('summary')?.textContent)));
  const reg=find(/^normas y plazos$|^regulacion$/),obs=find(/^temas$|^observatorios$/),data=find(/^historico y datos$|^datos$/),reports=find(/^reporte y fuentes$/);
  if(reg&&obs&&data&&reports&&home){
   const anchors=[...nav.querySelectorAll('a')],exact=(a,path)=>a.href===url(path);
   const radar=anchors.find(a=>exact(a,'radar/')),agenda=anchors.find(a=>exact(a,'calendario/'));
   if(radar&&agenda){
    const label=(g,t)=>g.querySelector('summary').textContent=t;
    label(reg,'Regulación');label(obs,'Observatorios');label(data,'Datos');label(reports,'Análisis');
    const obsMenu=obs.querySelector('.nav-menu');for(const a of anchors.filter(a=>exact(a,'telecomunicaciones/')||exact(a,'data-centers/')))obsMenu.append(a);
    const resources=document.createElement('details');resources.className='nav-group';const summary=document.createElement('summary');summary.textContent='Recursos';const menu=document.createElement('div');menu.className='nav-menu';
    for(const a of [...reports.querySelectorAll('a')])if(exact(a,'fuentes/')||exact(a,'metodologia/'))menu.append(a);
    resources.append(summary,menu);radar.textContent='Radar';agenda.textContent='Agenda';home.textContent='Inicio';
    const unknown=[...nav.children].filter(x=>!groups.includes(x)&&x!==home&&x!==radar&&x!==agenda);
    nav.replaceChildren(home,radar,reg,obs,data,agenda,reports,resources,...unknown);
    for(const g of nav.querySelectorAll(':scope > details'))g.classList.toggle('nav-active',!!g.querySelector('[aria-current="page"]'));
   }
  }else if(home)home.textContent='Inicio';
 }

 const original=header.querySelector('.search-box,.nav-search');
 const makeButton=()=>{const button=document.createElement('button');button.type='button';button.className='ts-search-button quiet-button';button.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg><span class="ts-search-label">Buscar</span><kbd>Ctrl / Cmd K</kbd>';button.setAttribute('aria-label','Buscar en TechScope (Ctrl o Comando K)');button.onclick=open;return button};
 if(original?.classList.contains('search-box')){original.classList.add('ts-original-search');original.before(makeButton());const input=original.querySelector('input');if(input)input.addEventListener('keydown',ev=>{if(ev.key==='Enter'&&document.body.dataset.defaultView!=='buscar'&&input.value.trim()){ev.preventDefault();const dest=new URL(url('buscar/'));dest.searchParams.set('q',input.value.trim());location.assign(dest.href);}});}
 else if(original?.classList.contains('nav-search'))original.replaceWith(makeButton());
 else header.append(makeButton());
 if(nav){header.append(nav);header.closest('.site-header')?.classList.add('ds-single-header');}
 const menu=document.getElementById('main-menu-toggle');if(menu&&nav){menu.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg><span>Men&uacute;</span>';menu.addEventListener('click',()=>{const open=menu.getAttribute('aria-expanded')!=='true';menu.setAttribute('aria-expanded',String(open));nav.classList.toggle('is-open',open);if(open)nav.querySelector('summary')?.focus()});nav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{menu.setAttribute('aria-expanded','false');nav.classList.remove('is-open')}));}

}
function bindActions(panel){panel.addEventListener('click',ev=>{const button=ev.target.closest('[data-ts-ics]');if(button){const item=recordsById.get(button.dataset.tsIcs);if(item)downloadEvent(item)}})}
function downloadEvent(x){const d=day(x.date||x.event_date);if(!d)return;const clean=v=>String(v||'').replace(/\\/g,'\\\\').replace(/\r?\n/g,'\\n').replace(/,/g,'\\,').replace(/;/g,'\\;');const dt=d.replace(/-/g,'');const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//TechScope Chile//Calendario//ES','BEGIN:VEVENT','UID:'+clean(id(x))+'@techscope-chile','DTSTAMP:'+new Date().toISOString().replace(/[-:]/g,'').replace(/\.\d{3}/,''),'DTSTART;VALUE=DATE:'+dt,'SUMMARY:'+clean(title(x)),'DESCRIPTION:'+clean('Fecha registrada; confirmar hora y vigencia en la fuente original. '+(x.url||'')),'END:VEVENT','END:VCALENDAR'];const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([lines.join('\r\n')+'\r\n'],{type:'text/calendar;charset=utf-8'}));a.download='techscope-'+dt+'.ics';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
async function home(){
 const hero=document.querySelector('.hero[data-view="resumen"]');if(!hero||document.body.dataset.defaultView)return;
 const h=hero.querySelector('h1'),copy=hero.querySelector('.hero-copy'),brief=document.getElementById('homepage-brief');

 hero.querySelector('.executive-metrics')?.remove();
 const dot=document.querySelector('.coverage-dot'),statusLink=document.getElementById('header-update');
 try{const homeData=await load('data/home.json'),health=homeData.source_health||{},coverage=health.state==='active'||health.state==='ok'?'activa':health.state==='manual'?'manual':'parcial';if(dot){dot.classList.toggle('is-ok',coverage==='activa');dot.classList.toggle('is-partial',coverage==='parcial');dot.classList.toggle('is-manual',coverage==='manual');}if(statusLink)statusLink.setAttribute('aria-label','Cobertura '+coverage+'. Consultar fuentes y metodología.');if(brief)brief.dataset.cut=homeData.generated_at||'';}
 catch{if(dot)dot.classList.add('is-partial');if(statusLink)statusLink.setAttribute('aria-label','No se pudo consultar el estado de las fuentes. Abrir fuentes y metodología.');}
}
async function dataCenterMap(main,anchor,nav){
 const panel=document.createElement('section');panel.className='dc-map-panel';panel.id='dc-territorio';panel.innerHTML='<h2>Distribución territorial de expedientes</h2><p role="status">Consultando cartografía y expedientes…</p>';anchor.before(panel);const jump=document.createElement('a');jump.href='#dc-territorio';jump.textContent='Mapa territorial';nav.prepend(jump);
 try{
 const [dc,geo]=await Promise.all([load('data/data-centers-seia.json'),load('data/territories.geojson')]);const projects=dc.items||[],features=(geo.features||[]).filter(f=>['05','13'].includes(String(f.properties.cut_reg).padStart(2,'0')));
 const group=new Map(),unmapped=[];for(const x of projects){const code=fold(x.region).includes('metropolitana')?'13':fold(x.region).includes('valparaiso')?'05':null;const f=features.find(f=>String(f.properties.cut_reg).padStart(2,'0')===code&&fold(f.properties.comuna)===fold(x.commune));if(!f){unmapped.push(x);continue}const k=String(f.properties.cut_com);if(!group.has(k))group.set(k,[]);group.get(k).push(x);}
 const rings=f=>f.geometry.type==='Polygon'?f.geometry.coordinates:f.geometry.type==='MultiPolygon'?f.geometry.coordinates.flat():[];
 const chosen=features.filter(f=>group.has(String(f.properties.cut_com)));if(!chosen.length)throw Error('No hay coincidencias territoriales verificadas');
 const all=chosen.flatMap(rings).flat();const minX=Math.min(...all.map(v=>v[0]))-.15,maxX=Math.max(...all.map(v=>v[0]))+.15,minY=Math.min(...all.map(v=>v[1]))-.15,maxY=Math.max(...all.map(v=>v[1]))+.15;
 const scale=Math.min(640/((maxX-minX)*.84),450/(maxY-minY)),px=x=>((x-minX)*.84*scale+20).toFixed(1),py=y=>((maxY-y)*scale+20).toFixed(1),w=Math.ceil((maxX-minX)*.84*scale+40),h=Math.ceil((maxY-minY)*scale+40);
 const rows=chosen.slice().sort((a,b)=>group.get(String(b.properties.cut_com)).length-group.get(String(a.properties.cut_com)).length);
 const mapPaths=features.filter(f=>rings(f).some(r=>r.some(v=>v[0]>=minX&&v[0]<=maxX&&v[1]>=minY&&v[1]<=maxY))).map(f=>{const k=String(f.properties.cut_com),n=group.get(k)?.length||0,path=rings(f).map(r=>r.map((v,i)=>(i?'L':'M')+px(v[0])+' '+py(v[1])).join(' ')+' Z').join(' ');return '<path d="'+path+'" fill="'+(n>=5?'#0F4C81':n>=2?'#0F766E':n?'#7BC5B9':'#E2E8F0')+'" stroke="white" stroke-width=".8" fill-rule="evenodd" '+(n?'data-code="'+e(k)+'" role="button" tabindex="0" aria-label="'+e(f.properties.comuna+', '+n+' expedientes')+'"':'')+'><title>'+e(f.properties.comuna+(n?' · '+n+' expedientes':''))+'</title></path>'}).join('');
 panel.innerHTML='<div class="section-heading"><div><h2>Distribución territorial de expedientes</h2><p>Comunas identificadas en la base del SEA · '+e(dateLabel(dc.captured_at))+'</p></div>'+link('Fuente SEA','https://sig.sea.gob.cl/mapadeproyectos/')+'</div><div class="dc-map-layout"><div class="dc-map-canvas"><svg viewBox="0 0 '+w+' '+h+'" role="group" aria-label="Mapa por comuna; no muestra ubicación exacta de instalaciones">'+mapPaths+'</svg><div class="dc-map-legend"><span><i style="background:#7BC5B9"></i>1</span><span><i style="background:#0F766E"></i>2–4</span><span><i style="background:#0F4C81"></i>5 o más</span><span><i style="background:#E2E8F0"></i>Sin expedientes en esta selección</span></div></div><div class="dc-map-side"><h3>Selecciona una comuna</h3><div class="dc-communes">'+rows.map(f=>{const k=String(f.properties.cut_com);return '<button type="button" data-code="'+e(k)+'"><span>'+e(f.properties.comuna)+'</span><strong>'+group.get(k).length+'</strong></button>'}).join('')+'</div><div class="dc-map-results" aria-live="polite"></div></div></div><p class="footnote">'+(projects.length-unmapped.length)+' de '+projects.length+' expedientes asignados a una comuna de forma inequívoca. '+unmapped.length+' sin asignación unívoca: '+e(unmapped.map(x=>x.commune||'Sin comuna').join(', ')||'ninguno')+'. No se duplican proyectos multicomunales. Cartografía: '+e(geo.metadata?.attribution||'DPA 2020')+'. Los expedientes no equivalen a instalaciones operativas.</p>';
 const choose=k=>{const records=group.get(k)||[];panel.querySelectorAll('[data-code]').forEach(b=>{b.classList.toggle('selected',b.dataset.code===k);b.setAttribute('aria-pressed',String(b.dataset.code===k))});panel.querySelector('.dc-map-results').innerHTML='<h3>'+e(records[0]?.commune||'Comuna')+'</h3>'+records.map(x=>'<article><strong>'+e(x.title)+'</strong><small>'+e(x.status)+' · '+e(dateLabel(x.date))+'</small>'+link('Expediente oficial',x.url)+'</article>').join('')};
 panel.querySelectorAll('[data-code]').forEach(b=>{b.onclick=()=>choose(b.dataset.code);b.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();choose(b.dataset.code)}}});choose(String(rows[0].properties.cut_com));
 }catch{panel.innerHTML='<h2>Distribución territorial de expedientes</h2><p>La cartografía no está disponible. Consulta el registro de expedientes más abajo.</p>'}
}
function organizeSector(){
const main=document.querySelector('.sector-main');if(!main)return;
const intro=main.querySelector('.sector-intro');if(!intro)return;
const route=location.pathname.split('/').filter(Boolean).at(-1);
const labels={'ciberseguridad':'Seguridad digital','ia-datos':'Inteligencia artificial y privacidad','economia-digital':'Mercados y plataformas','telecomunicaciones':'Conectividad y espectro','data-centers':'Infraestructura y ambiente','homologaciones':'Equipos y certificaciones'};
if(labels[route])intro.querySelector('.eyebrow').textContent=labels[route];
const headings=[...main.querySelectorAll(':scope > h2, :scope > .sector-latest > h2')];const nav=document.createElement('nav');nav.className='sector-jump';nav.setAttribute('aria-label','Contenido del observatorio');
headings.forEach((h,i)=>{h.id=h.id||'sector-seccion-'+(i+1);const a=document.createElement('a');a.href='#'+h.id;a.textContent=h.textContent;nav.append(a)});
intro.after(nav);
 if(route==='data-centers'){const register=headings.find(h=>h.textContent.includes('Registro de expedientes'));if(register)dataCenterMap(main,register,nav);}

const adjacent=document.querySelector('.sector-nav');if(adjacent){adjacent.classList.add('sector-nav-secondary');const link=document.createElement('a');link.href=url('homologaciones/');link.textContent='Homologaciones';if(![...adjacent.querySelectorAll('a')].some(a=>a.href===link.href))adjacent.append(link);[...adjacent.querySelectorAll('a')].forEach(a=>{if(a.href===location.href.split('?')[0].split('#')[0])a.setAttribute('aria-current','page')});}
const records=main.querySelector('#sector-records');if(records){records.classList.add('sector-document-grid');records.querySelectorAll('[data-record]').forEach(r=>{const badge=document.createElement('span');const [label,key]=types[r.dataset.type]||['Documento','documento'];badge.className='ts-type ts-type-'+key;badge.textContent=label;r.prepend(badge)});const select=main.querySelector('#sector-type');if(select){for(const key of new Set([...records.querySelectorAll('[data-record]')].map(x=>x.dataset.type))){if(key&&!Array.from(select.options).some(o=>o.value===key)){const opt=document.createElement('option');opt.value=key;opt.textContent=types[key]?.[0]||key;select.append(opt)}}}}
}
function organizeViews(){
const main=document.getElementById('main');if(!main)return;
if(document.body.dataset.defaultView==='radar'){
 const results=document.getElementById('novedades'),topic=main.querySelector('.topic-section');
 if(results&&topic)main.insertBefore(results,topic);
 const form=document.getElementById('filters');if(form){const d=document.createElement('details');d.className='ts-radar-filter';d.innerHTML='<summary>Filtrar histórico por materia, organismo y fecha</summary>';form.before(d);d.append(form);const mq=matchMedia('(min-width: 651px)');d.open=mq.matches;mq.addEventListener('change',()=>d.open=mq.matches);}

}
}
document.body.dataset.tsTopic=location.pathname.split("/").filter(Boolean).at(-1)||"";setupHeader();setupAccessibility();organizeViews();organizeSector();home();
const main=document.querySelector('main'),pathParts=location.pathname.slice(root.pathname.length).split('/').filter(Boolean);
if(main&&pathParts.length&&!main.querySelector('.breadcrumb')&&document.querySelector('.site-header')){
 const labels={'radar':'Radar regulatorio','boletin-oficial':'Boletín Oficial','biblioteca':'Biblioteca normativa','calendario':'Calendario','ciberseguridad':'Ciberseguridad','ia-datos':'IA y datos personales','economia-digital':'Economía digital','telecomunicaciones':'Telecomunicaciones','data-centers':'Data Centers','datos':'Estadísticas y atlas','territorio':'Territorio','buscar':'Buscar','reportes':'Reportes','fuentes':'Fuentes y metodología','comparador':'Comparador','homologaciones':'Homologaciones','obligaciones':'Obligaciones','oiv':'Registro OIV','licitaciones':'Compras públicas','voces':'Voces del ecosistema'};
 const crumb=document.createElement('nav');crumb.className='breadcrumb premium-breadcrumb';crumb.setAttribute('aria-label','Ruta de navegación');const a=document.createElement('a');a.href=root.href;a.textContent='Inicio';crumb.append(a,document.createTextNode(' / '));const current=document.createElement('span');current.setAttribute('aria-current','page');current.textContent=labels[pathParts[0]]||main.querySelector('h1')?.textContent||pathParts[0];crumb.append(current);main.prepend(crumb);
}
const sectorIntro=document.querySelector('.sector-intro');if(sectorIntro){for(const el of sectorIntro.querySelectorAll('p,small,.sector-summary')){if(/0 series estad.sticas disponibles/.test(el.textContent)){el.innerHTML=el.innerHTML.replace(/\s*[·|]\s*<strong>0<\/strong>\s*series estad.sticas disponibles/g,'')}}}
const searchHeading=document.querySelector('section[data-view="buscar"] .section-heading p');if(searchHeading)searchHeading.hidden=true;

// UX: keep search within its own page and prevent supplementary homepage modules leaking into other views.
if(document.body.dataset.defaultView==='buscar'){
 const box=document.querySelector('.header-row .search-box'), section=document.querySelector('section[data-view="buscar"]'), results=document.getElementById('global-results');
 if(box&&section&&results){box.classList.remove('ts-original-search');box.classList.add('ts-page-search');section.insertBefore(box,results);const input=box.querySelector('input');if(input){input.placeholder='Ley, organismo, tema o número de boletín';}}
}
const optional=document.getElementById('optional-coverage');if(optional&&document.body.dataset.defaultView&&document.body.dataset.defaultView!=='resumen')optional.hidden=true;


function enhanceObservatories(){
 const main=document.querySelector('main');if(!main)return;
 const route=location.pathname.slice(root.pathname.length).split('/').filter(Boolean)[0]||'';
 const themes={
 'ciberseguridad':['#315CA8','M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M9 12l2 2 4-4'],
 'ia-datos':['#7956AC','M6 6h12v12H6z M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3 M10 10h4v4h-4z'],
 'economia-digital':['#278267','M3 3v18h18 M7 16l4-5 4 3 6-8'],
 'telecomunicaciones':['#087F80','M12 8v13m-5 0h10M8 14a6 6 0 0 1 0-8m8 0a6 6 0 0 1 0 8'],
 'data-centers':['#416480','M3 3h18v8H3z M3 13h18v8H3z M7 7h.01M7 17h.01M11 7h6m-6 10h6'],
 'homologaciones':['#89602C','M6 3h12v18H6z M9 8h6m-6 4h6m-6 4 2 2 4-4'],
 'territorio':['#407F79','M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15m6-12v15'],
 'datos':['#407F79','M3 3v18h18 M7 17v-5m5 5V7m5 10V4']};
 const conf=themes[route];if(!conf)return;main.classList.add('premium-observatory');main.dataset.observatory=route;main.style.setProperty('--obs-accent',conf[0]);
 const intro=main.querySelector('.sector-intro');
 if(intro){
  intro.classList.add('obs-hero');
  const mark=document.createElement('div');mark.className='obs-hero-mark';mark.setAttribute('aria-hidden','true');mark.innerHTML='<svg viewBox="0 0 24 24"><path d="'+conf[1]+'"/></svg>';intro.append(mark);
  const summary=intro.querySelector('.sector-summary');
  if(summary){const metrics=document.createElement('div');metrics.className='obs-metrics';for(const strong of summary.querySelectorAll('strong')){let next=strong.nextSibling;let label=next?.nodeType===3?next.textContent.split('\u00b7')[0].trim():'';if(!label||(!Number(strong.textContent)&&/series/.test(label)))continue;const card=document.createElement('div');card.className='obs-metric';const value=document.createElement('strong');value.textContent=strong.textContent;const small=document.createElement('span');small.textContent=label;card.append(value,small);metrics.append(card);}if(metrics.children.length){summary.after(metrics);summary.hidden=true;}}
 }
 const jump=main.querySelector('.sector-jump');
 if(jump){for(const [i,h] of [...main.querySelectorAll(':scope > section > h2')].entries()){h.id=h.id||'obs-nested-'+(i+1);if(!h.closest('#dc-territorio')&&!jump.querySelector('a[href="#'+h.id+'"]')){const a=document.createElement('a');a.href='#'+h.id;a.textContent=h.textContent;jump.prepend(a);}}
 const sorted=[...jump.querySelectorAll('a[href^="#"]')].sort((a,b)=>{const x=document.getElementById(a.hash.slice(1)),y=document.getElementById(b.hash.slice(1));return x&&y?(x.compareDocumentPosition(y)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1):0;});sorted.forEach(a=>jump.append(a));jump.classList.add('obs-jump');if(jump.children.length){const label=document.createElement('span');label.className='obs-jump-label';label.textContent='En este observatorio';jump.prepend(label);const links=[...jump.querySelectorAll('a[href^="#"]')];if('IntersectionObserver' in window){const io=new IntersectionObserver(es=>{for(const en of es)if(en.isIntersecting)for(const a of links)a.toggleAttribute('data-current',a.hash==='#'+en.target.id)},{rootMargin:'-12% 0px -68% 0px'});links.map(a=>document.getElementById(a.hash.slice(1))).filter(Boolean).forEach(t=>io.observe(t));}}}
 const local=main.querySelector('.sector-local-nav');
 if(jump&&local){for(const a of [...local.querySelectorAll('a')]){const dest=a.hash&&document.getElementById(a.hash.slice(1));const represented=[...jump.querySelectorAll('a')].some(b=>b.href===a.href||(dest&&b.hash&&dest.contains(document.getElementById(b.hash.slice(1)))));if(!represented)jump.append(a);}local.remove();}
 if(jump){jump.tabIndex=0;jump.setAttribute('aria-label','Secciones del observatorio');}
 for(const h of main.querySelectorAll(':scope > h2, :scope > section > h2'))h.classList.add('obs-section-title');
 const framework=main.querySelector('.reg-framework');if(framework){framework.classList.add('obs-framework');for(const card of framework.querySelectorAll('.reg-item')){const status=card.querySelector('p > strong');if(status&&status.parentElement.childElementCount===1&&status.parentElement.textContent.trim()===status.textContent.trim())status.parentElement.classList.add('obs-reg-status');card.querySelector('.data-note')?.classList.add('obs-reg-meta');}}
 for(const t of main.querySelectorAll('table.reg-calendar')){t.classList.add('obs-timeline');for(const r of t.tBodies[0]?.rows||[]){r.cells[0]?.classList.add('obs-date-cell');r.cells[2]?.classList.add('obs-status-cell');}}
 for(const t of main.querySelectorAll('.legislative-pipeline table')){t.classList.add('obs-pipeline');for(const r of t.tBodies[0]?.rows||[]){r.cells[1]?.classList.add('obs-status-cell');r.cells[2]?.classList.add('obs-urgency-cell');}}
 if(route==='telecomunicaciones'){for(const t of main.querySelectorAll('.telecom-panel table')){const heads=[...t.querySelectorAll('thead th')].map(x=>x.textContent.trim());if(heads[1]!=='Participaci\u00f3n')continue;t.classList.add('obs-share-table');for(const row of t.tBodies[0]?.rows||[]){const cell=row.cells[1],match=cell?.textContent.trim().match(/^([\d,\.]+)\s*%$/);if(!match)continue;const v=Number(match[1].replace(/\./g,'').replace(',','.'));if(!Number.isFinite(v)||v<0||v>100)continue;const rail=document.createElement('span');rail.className='obs-share-rail';rail.setAttribute('aria-hidden','true');const fill=document.createElement('i');fill.style.width=v+'%';rail.append(fill);cell.prepend(rail);cell.classList.add('obs-share-cell');}}}
 if(route==='economia-digital'||route==='telecomunicaciones'){for(const card of main.querySelectorAll('.sector-series')){card.classList.add('obs-series-card');const img=card.querySelector('.series-svg');if(img){img.loading='lazy';img.decoding='async';}card.querySelector(':scope > strong')?.classList.add('obs-series-value');}}
 if(route==='data-centers'){const t=[...main.querySelectorAll('table')].find(t=>[...t.querySelectorAll('thead th')].some(x=>x.textContent.includes('Estado ambiental')));if(t){const idx=[...t.querySelectorAll('thead th')].findIndex(x=>x.textContent.includes('Estado ambiental'));const counts=new Map();for(const r of t.tBodies[0]?.rows||[]){const key=r.cells[idx]?.textContent.trim();if(key)counts.set(key,(counts.get(key)||0)+1);}const total=[...counts.values()].reduce((a,b)=>a+b,0);if(total){const overview=document.createElement('section');overview.className='obs-seia-status';const h=document.createElement('h3');h.textContent='Expedientes por estado ambiental registrado';const note=document.createElement('p');note.className='data-note';note.textContent='Distribuci\u00f3n de '+total+' filas del registro visible, no de instalaciones operativas.';const list=document.createElement('div');list.className='obs-status-bars';for(const [label,n] of [...counts].sort((a,b)=>b[1]-a[1])){const item=document.createElement('div');const title=document.createElement('span');title.textContent=label;const count=document.createElement('strong');count.textContent=n;const bar=document.createElement('span');bar.className='obs-share-rail';bar.setAttribute('aria-hidden','true');const fill=document.createElement('i');fill.style.width=n/total*100+'%';bar.append(fill);item.append(title,count,bar);list.append(item);}overview.append(h,note,list);(t.closest('.table-scroll')||t).before(overview);}}}
 if(route==='homologaciones'){main.querySelector('.sector-filter')?.classList.add('obs-technical-filter');for(const t of main.querySelectorAll('table.data-table'))t.classList.add('obs-technical-table');}
 if(route==='territorio'&&!location.pathname.slice(root.pathname.length).split('/').filter(Boolean)[1]){const grid=main.querySelector(':scope > .sector-links');if(grid){grid.classList.add('obs-region-grid');const links=[...grid.querySelectorAll('a')];const label=document.createElement('label');label.className='obs-region-search';label.textContent='Buscar regi\u00f3n';const input=document.createElement('input');input.type='search';input.placeholder='Nombre de la regi\u00f3n';label.append(input);const status=document.createElement('p');status.className='data-note';status.setAttribute('role','status');grid.before(label,status);const update=()=>{let count=0;for(const a of links){a.hidden=!fold(a.textContent).includes(fold(input.value));if(!a.hidden)count++;}status.textContent=count+' de '+links.length+' regiones';};input.addEventListener('input',update);update();}}
 if(route==='datos'){for(const h of main.querySelectorAll('section[data-view="estadisticas"] h2,section[data-view="datos"] h2'))h.classList.add('obs-section-title');}
 for(const f of main.querySelectorAll('.sector-filter'))f.classList.add('obs-filter');
 for(const t of main.querySelectorAll('.table-scroll,.sector-series-table')){if(!t.hasAttribute('tabindex'))t.tabIndex=0;if(!t.hasAttribute('role'))t.setAttribute('role','region');if(!t.hasAttribute('aria-label'))t.setAttribute('aria-label','Tabla desplazable');}
}
enhanceObservatories();


function refineDocumentFilters(){
 const rootEl=document.querySelector('#sector-records'),type=document.querySelector('#sector-type'),query=document.querySelector('#sector-query');if(!rootEl||!type||!query)return;
 const container=query.closest('.sector-filter');if(!container)return;
 const label=document.createElement('label');label.textContent='Desde';const from=document.createElement('input');from.type='date';label.append(from);
 const label2=document.createElement('label');label2.textContent='Hasta';const to=document.createElement('input');to.type='date';label2.append(to);
 const reset=document.createElement('button');reset.type='button';reset.className='quiet-button';reset.textContent='Restablecer';
 container.append(label,label2,reset);
 // Additional date constraints are consumed by sector.js, including CSV export.
 for(const input of [from,to])input.addEventListener('change',()=>{rootEl.dataset.dateFrom=from.value;rootEl.dataset.dateTo=to.value;query.dispatchEvent(new Event('input'));});
 reset.onclick=()=>{query.value='';type.value='';from.value='';to.value='';rootEl.dataset.dateFrom='';rootEl.dataset.dateTo='';query.dispatchEvent(new Event('input'));};
}
refineDocumentFilters();


function editorialPhotography(){
 const route=location.pathname.slice(root.pathname.length).split('/').filter(Boolean)[0]||'';
 const photos={
  'economia-digital':['santiago','Santiago de Chile','Skyline of Santiago, Chile','https://commons.wikimedia.org/wiki/File:Skyline_of_Santiago,_Chile.jpg','CC0 1.0','https://creativecommons.org/publicdomain/zero/1.0/'],
  'telecomunicaciones':['telecom','Antenas en Puerto Montt, Chile','Ivotoledo45','https://commons.wikimedia.org/wiki/File:Antenas_PtoMontt.jpg','CC BY-SA 4.0','https://creativecommons.org/licenses/by-sa/4.0/'],
  'data-centers':['data-center','Racks en un centro de datos en Sydney, Australia. Imagen referencial; no corresponde a un expediente chileno.','Lgate74','https://commons.wikimedia.org/wiki/File:Dcentre_racks.jpg','CC BY 3.0','https://creativecommons.org/licenses/by/3.0/'],
  'calendario':['congreso','Congreso Nacional en Valpara\u00edso','ShootingStarMax','https://commons.wikimedia.org/wiki/File:Edificio_del_Congreso_Nacional_de_Chile_(Valpara%C3%ADso).jpg','CC BY-SA 4.0','https://creativecommons.org/licenses/by-sa/4.0/']
 };
 const photo=photos[route];if(!photo)return;
 const main=document.querySelector('main');const anchor=main?.querySelector('.sector-jump')||main?.querySelector('.regulatory-hero')||main?.querySelector('.premium-breadcrumb,.breadcrumb');if(!anchor)return;
 const figure=document.createElement('figure');figure.className='obs-editorial-photo';const img=document.createElement('img');img.src=url('assets/editorial/'+photo[0]+'.webp');img.alt=photo[1];img.loading='lazy';img.decoding='async';img.width=1100;img.height=500;
 const cap=document.createElement('figcaption');const description=document.createElement('span');description.textContent=photo[1];const credits=document.createElement('small');const source=document.createElement('a');source.href=photo[3];source.textContent=photo[2];const license=document.createElement('a');license.href=photo[5];license.textContent=photo[4];credits.append(source,document.createTextNode(' \u00b7 '),license,document.createTextNode(' \u00b7 Redimensionada y convertida a WebP.'));cap.append(description,credits);figure.append(img,cap);anchor.after(figure);
}
editorialPhotography();

// Give keyboard-scrollable table landmarks distinct accessible names.
const scrollRegions=[...document.querySelectorAll('[role="region"][aria-label="Tabla desplazable"]')];
scrollRegions.forEach((region,i)=>{const table=region.querySelector("table");const caption=table?.querySelector("caption")?.textContent.trim();const headers=[...(table?.querySelectorAll("thead th")||[])].slice(0,2).map(h=>h.textContent.trim()).filter(Boolean).join(" / ");region.setAttribute("aria-label","Tabla "+(i+1)+(caption?": "+caption:headers?": "+headers:""));});

function executivePanel(){
 if(location.pathname!==root.pathname||document.body.dataset.defaultView)return;
 const anchor=document.getElementById('editorial-home');if(!anchor)return;
 const panel=document.createElement('section');panel.className='executive-panel section';panel.id='panel-ejecutivo';
 panel.innerHTML='<div class="section-heading"><div><h2>Panel ejecutivo</h2><p>Exploraci\u00f3n del archivo documental indexado, no una medici\u00f3n exhaustiva de actividad nacional.</p></div><a href="'+url('radar/')+'">Ver radar completo</a></div><details class="exec-details"><summary>Explorar actividad por per\u00edodo, materia y organismo</summary><div class="exec-body"><p role="status" class="exec-status">Abre el panel para consultar los datos.</p></div></details>';
 const brief=document.getElementById('homepage-brief');(brief||anchor).after(panel);const action=document.querySelector('.hero-actions');if(action){const a=document.createElement('a');a.href='#panel-ejecutivo';a.className='hero-secondary';a.textContent='Panel ejecutivo';a.addEventListener('click',()=>{panel.querySelector('details').open=true;});panel.querySelector('details')?.before(a);}
 const details=panel.querySelector('details'),body=panel.querySelector('.exec-body');let loaded=false;
 details.addEventListener('toggle',async()=>{if(!details.open||loaded)return;loaded=true;body.textContent='Cargando registros\u2026';
 try{const [records,tax]=await Promise.all([load('data/records.json'),load('data/taxonomy.json')]);const rows=Array.isArray(records)?records:(records.items||[]);const categories=tax.categories||[];const categoryNames=new Map(categories.map(x=>[x.id,x.name]));
 const typeLabels={norma:'Norma',noticia:'Noticia',evento:'Evento',consulta:'Consulta',proyecto_ley:'Proyecto de ley',votacion:'Votaci\u00f3n',indicacion:'Indicaci\u00f3n',informe_legislativo:'Informe legislativo',dictamen:'Dictamen'};
 body.innerHTML='<div class="exec-filters"><label>Per\u00edodo <select id="exec-period"><option value="7">7 d\u00edas</option><option value="30">30 d\u00edas</option><option value="90">90 d\u00edas</option><option value="all">Todo el archivo</option></select></label><label>Materia <select id="exec-category"><option value="">Todas</option></select></label><label>Tipo <select id="exec-type"><option value="">Todos</option></select></label><label>Organismo <select id="exec-org"><option value="">Todos</option></select></label><button type="button" class="quiet-button" id="exec-reset">Restablecer</button><button type="button" class="quiet-button" id="exec-csv">CSV</button></div><p class="data-note" id="exec-date"></p><div class="exec-metrics" aria-live="polite"></div><div class="exec-visuals"><div><h3>Registros por materia</h3><p class="data-note">Un registro puede pertenecer a m\u00e1s de una materia.</p><div id="exec-categories" class="exec-bars"></div></div><div><h3>Registros por tipo</h3><div id="exec-types" class="exec-bars"></div></div></div><h3>\u00daltimos registros de la selecci\u00f3n</h3><div id="exec-recent"></div>';
 const q=id=>panel.querySelector('#exec-'+id);for(const x of categories)q('category').add(new Option(x.name,x.id));for(const x of [...new Set(rows.map(r=>r.record_type).filter(Boolean))].sort())q('type').add(new Option(typeLabels[x]||x,x));for(const x of [...new Set(rows.map(r=>r.organization).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es')))q('org').add(new Option(x,x));
 const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());let filtered=[];
 const bars=(el,counts,labels,select)=>{el.replaceChildren();const entries=[...counts].sort((a,b)=>b[1]-a[1]).slice(0,10),max=Math.max(1,...entries.map(x=>x[1]));if(!entries.length){el.textContent='Sin registros en esta selecci\u00f3n.';return;}for(const [key,n] of entries){const button=document.createElement('button');button.type='button';button.className='exec-bar';button.setAttribute('aria-label',(labels.get?.(key)||labels[key]||key)+': '+n+' registros; filtrar');const label=document.createElement('span');label.textContent=labels.get?.(key)||labels[key]||key;const num=document.createElement('strong');num.textContent=n;const rail=document.createElement('span');rail.className='obs-share-rail';rail.setAttribute('aria-hidden','true');const fill=document.createElement('i');fill.style.width=n/max*100+'%';rail.append(fill);button.append(label,num,rail);button.onclick=()=>{q(select).value=key;render()};el.append(button);}};
 function render(){const period=q('period').value;const start=period==='all'?'':new Date(Date.parse(today+'T12:00:00Z')-(Number(period)-1)*86400000).toISOString().slice(0,10);
 filtered=rows.filter(r=>{const date=day(r.published_at);return (period==='all'||(date&&date>=start&&date<=today))&&(!q('category').value||(r.category_ids||[]).includes(q('category').value))&&(!q('type').value||r.record_type===q('type').value)&&(!q('org').value||r.organization===q('org').value);});
 q('date').textContent=period==='all'?'Archivo completo, incluye registros sin fecha de publicaci\u00f3n.':'Fecha de publicaci\u00f3n, '+start+' a '+today+' (Chile). Se excluyen registros sin fecha y futuros.';
 const cc=new Map(),tt=new Map();for(const r of filtered){for(const c of new Set(r.category_ids||[]))cc.set(c,(cc.get(c)||0)+1);const t=r.record_type||'sin tipo';tt.set(t,(tt.get(t)||0)+1);}
 const m=panel.querySelector('.exec-metrics');m.replaceChildren();for(const [label,v] of [['Registros indexados',filtered.length],['Organismos distintos',new Set(filtered.map(r=>r.organization).filter(Boolean)).size],['Materias presentes',cc.size]]){const card=document.createElement('div');const strong=document.createElement('strong');strong.textContent=v.toLocaleString('es-CL');const span=document.createElement('span');span.textContent=label;card.append(strong,span);m.append(card);}
 bars(q('categories'),cc,categoryNames,'category');bars(q('types'),tt,typeLabels,'type');
 const recent=q('recent');recent.replaceChildren();for(const r of [...filtered].sort((a,b)=>String(b.published_at||'').localeCompare(String(a.published_at||''))).slice(0,6)){const item=document.createElement('article');const linkEl=document.createElement('a');linkEl.href=safe(r.detail_url||r.url);linkEl.textContent=r.title||'Documento';const meta=document.createElement('small');meta.textContent=[day(r.published_at),r.organization].filter(Boolean).join(' \u00b7 ');item.append(meta,linkEl);recent.append(item);}if(!filtered.length)recent.textContent='No hay coincidencias.';
 }
 for(const id of ['period','category','type','org'])q(id).addEventListener('change',render);q('reset').onclick=()=>{q('period').value='7';for(const id of ['category','type','org'])q(id).value='';render()};
 q('csv').onclick=()=>{const csv=v=>'"'+String(v??'').replace(/^[=+\-@]/,"'$&").replaceAll('"','""')+'"';const data=[['fecha','titulo','organismo','tipo','fuente'],...filtered.map(r=>[day(r.published_at),r.title,r.organization,r.record_type,r.url])].map(r=>r.map(csv).join(',')).join('\r\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',data],{type:'text/csv;charset=utf-8'}));a.download='techscope-panel.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);};render();
 }catch(error){loaded=false;body.textContent='No se pudo cargar el panel. Cierra y vuelve a abrir para reintentar.';console.error(error);}});
}
executivePanel();



function enrichHomepage(){
 if(location.pathname!==root.pathname||document.body.dataset.defaultView)return;
 const editorial=document.querySelector('#editorial-home');if(!editorial||document.querySelector('#home-sector-monitor'))return;
 const hero=document.querySelector('.hero');const title=hero?.querySelector('h1');
 const num=v=>new Intl.NumberFormat('es-CL',{maximumFractionDigits:2}).format(v);
 const make=(id,title,desc,path,label)=>{const section=document.createElement('section');section.id=id;section.className='home-intel-section';section.innerHTML='<div class="section-heading"><div><h2>'+e(title)+'</h2><p>'+e(desc)+'</p></div><a href="'+url(path)+'">'+e(label)+'</a></div><div class="home-intel-body"><p class="data-note" role="status">Consultando datos disponibles...</p></div>';return section;};
 const render=(section,fn)=>{const body=section.querySelector('.home-intel-body');Promise.resolve().then(fn).then(html=>{body.innerHTML=html;}).catch(()=>{body.innerHTML='<p class="data-note">No se pudo cargar este resumen. Consulta el enlace del módulo para acceder a su contenido.</p>';});};
 const lazy=(section,fn)=>{if(!('IntersectionObserver' in window)){render(section,fn);return}const io=new IntersectionObserver(entries=>{if(entries.some(x=>x.isIntersecting)){io.disconnect();render(section,fn)}},{rootMargin:'450px'});io.observe(section);};
 const getPage=async path=>{const res=await fetch(url(path),{cache:'no-store'});if(!res.ok)throw Error('HTTP '+res.status);return new DOMParser().parseFromString(await res.text(),'text/html')};
 const clean=t=>String(t||'').replace(/^\d{2}\/\d{2}\/\d{4}\s+/,'').replace(/\s+(?:El|En los autos) (?:\d{1,2} de [a-záéíóú]+ de \d{4}|Rol\b).*$/i,'').trim();
 const line=(title,meta,href)=>'<article class="home-intel-line"><p>'+e(meta)+'</p><h3><a href="'+e(safe(href))+'">'+e(clean(title))+'</a></h3></article>';
 // A compact update control replaces technical coverage counters on the landing page.
 const update=document.createElement('div');update.className='home-refresh-bar';
 const details=document.createElement('div');details.className='home-refresh-info';
 const stamp=document.createElement('span');stamp.className='home-refresh-date';stamp.setAttribute('role','status');stamp.textContent='Consultando fecha del último corte...';
 const help=document.createElement('small');help.textContent='Actualiza la página para consultar los datos publicados más recientes.';
 details.append(stamp,help);
 const refresh=document.createElement('button');refresh.type='button';refresh.className='home-refresh-button quiet-button';
 refresh.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 8a7 7 0 0 1 12-2l2 3M4 15l2 3a7 7 0 0 0 12-2"/></svg><span>Actualizar datos</span>';
 refresh.onclick=()=>{refresh.disabled=true;refresh.querySelector('span').textContent='Actualizando...';const next=new URL(location.href);next.searchParams.set('actualizar',String(Date.now()));location.replace(next.href);};
 update.append(details,refresh);const pulse=document.querySelector('.ds-pulse');if(pulse&&hero){hero.after(pulse);editorial.after(update);}else hero?.after(update);
 load('data/source_status.json').then(data=>{const sources=data.sources||[],bad=sources.filter(x=>!['active','ok'].includes(x.status));stamp.textContent=(data.generated_at?'Último corte: '+dateLabel(data.generated_at):'Fecha del corte no disponible')+(bad.length?' · Cobertura parcial: '+bad.length+' de '+sources.length+' fuentes con incidencias':'');if(bad.length){const link=document.createElement('a');link.href=url('fuentes/');link.textContent='Ver estado y última captura por fuente';details.append(link);}}).catch(()=>{stamp.textContent='Fecha y cobertura del corte no disponibles';});
 const sectors=[['ciberseguridad','Ciberseguridad','#315CA8'],['ia-datos','IA y datos personales','#7956AC'],['economia-digital','Economía digital','#278267'],['telecomunicaciones','Telecomunicaciones','#087F80'],['data-centers','Data Centers','#416480'],['inteligencia-empresarial','Inteligencia empresarial','#89602C']];
 const sector=make('home-sector-monitor','Actualidad por observatorio','Últimos documentos disponibles en cada área, con fecha y fuente.','radar/','Explorar archivo');
 const explore=editorial.querySelector('.premium-explore');if(explore)explore.after(sector);else editorial.append(sector);
 lazy(sector,async()=>{
  const cards=await Promise.all(sectors.map(async([path,name,color])=>{let body='';
   try{const doc=await getPage(path+'/');const summary=doc.querySelector('.sector-summary')?.textContent.trim()||'';const items=[...doc.querySelectorAll('#sector-latest .weekly-card')].slice(0,3);
   body=(summary?'<p class="home-intel-sector-summary">'+e(summary)+'</p>':'')+items.map(x=>{const a=x.querySelector('h3 a, a');if(!a)return '';return line(a.textContent,x.querySelector('.weekly-meta')?.textContent.trim()||'',new URL(a.getAttribute('href'),url(path+'/')).href)}).join('');
   if(!items.length)body+='<p class="home-intel-note">Sin novedades verificables en la ventana del observatorio. Consulta sus documentos, obligaciones y fuentes.</p>';
   }catch{body='<p class="home-intel-note">Resumen no disponible. Consulta directamente el observatorio.</p>';}
   return '<article class="home-intel-sector" style="--home-sector-accent:'+color+'"><h3><a href="'+url(path+'/')+'">'+e(name)+'</a></h3>'+body+'<a class="home-intel-more" href="'+url(path+'/')+'">Explorar observatorio →</a></article>';
  }));return '<div class="home-intel-sector-grid">'+cards.join('')+'</div>';
 });
 const deadlines=make('home-deadlines-monitor','Próximos hitos y obligaciones','Fechas registradas; distingue sesiones, audiencias y plazos legales.','calendario/','Calendario completo');
 const grid=editorial.querySelector('.premium-editorial-grid');if(grid)grid.after(deadlines);else editorial.prepend(deadlines);
 lazy(deadlines,async()=>{const cal=await load('data/regulatory-calendar.json');const rows=(cal.items||[]).filter(x=>x.date>=today&&!/cancelad|suspendid|vencid/i.test(x.status||'')).sort((a,b)=>a.date.localeCompare(b.date)).slice(0,7);return '<div class="home-intel-deadlines">'+(rows.map(x=>'<article><time datetime="'+e(x.date)+'">'+e(dateLabel(x.date))+'</time><div><small>'+e(x.kind||'Hito')+' · '+e(x.organization||'')+'</small><h3><a href="'+e(safe(x.url))+'">'+e(x.title)+'</a></h3><p>'+e(x.date_basis==='calculated'?'Fecha calculada; verificar cumplimiento.':x.status||'Fecha registrada')+'</p></div></article>').join('')||'<p>Sin próximos hitos identificados en este corte.</p>')+'</div>';});
 const data=make('home-digital-data','Chile digital en cifras','Último período de cada serie, con fuente original. Los gráficos no son proyecciones.','datos/','Explorar estadísticas');
 editorial.append(data);
 const stats=()=>load('data/statistics.json');
 lazy(data,async()=>{const j=await stats();const ids=['subtel-fixed-internet','subtel-5g-connections','IT.NET.USER.ZS','bcch-online-share','BX.GSR.CCIS.CD','nic-cl-domains-stock'];const cards=ids.map(id=>(j.indicators||[]).find(x=>x.id===id)).filter(Boolean).map(x=>{
  const obs=(x.observations||[]).filter(v=>typeof v.value==='number'&&Number.isFinite(v.value)).slice(-12);if(!obs.length)return '';const last=obs.at(-1),lo=Math.min(...obs.map(v=>v.value)),hi=Math.max(...obs.map(v=>v.value)),points=obs.map((v,i)=>((i/Math.max(1,obs.length-1))*148+6).toFixed(1)+','+(42-(hi===lo?.5:(v.value-lo)/(hi-lo))*34).toFixed(1)).join(' ');
  const val=x.unit.startsWith('%')?num(last.value)+' %':num(last.value);
  const graph=obs.length>1?'<svg class="home-spark" viewBox="0 0 160 48" role="img" aria-label="'+e('Evolución de '+obs[0].period+' a '+last.period)+'"><polyline points="'+points+'" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>':'';
  return '<article class="home-intel-stat"><h3>'+e(x.title)+'</h3><strong>'+e(val)+'</strong><p>'+e(x.unit)+' · '+e(last.period)+'</p>'+graph+'<small><a href="'+e(safe(last.source_url||x.source_url))+'">'+e(x.source||'Fuente original')+'</a> · <a href="'+url('datos/')+'">Serie completa</a></small></article>';
 });return '<div class="home-intel-stat-grid">'+cards.join('')+'</div>';});
 const infrastructure=make('home-infrastructure','Infraestructura digital y territorio','Expedientes ambientales registrados y conectividad de hogares.','data-centers/','Ver Data Centers');
 editorial.append(infrastructure);
 lazy(infrastructure,async()=>{const [dc,j]=await Promise.all([load('data/data-centers-seia.json'),stats()]);const rows=dc.items||[],counts={};for(const x of rows)counts[x.status||'Sin estado']=(counts[x.status||'Sin estado']||0)+1;
  const bars=Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([k,v])=>'<div class="home-intel-bar"><span>'+e(k)+'</span><strong>'+num(v)+'</strong><span class="obs-share-rail" aria-hidden="true"><i style="width:'+v/Math.max(rows.length,1)*100+'%"></i></span></div>').join('');
  const territories=j.territories||{},regions=(territories.regions||[]).filter(x=>typeof x.services?.fixed?.percent==='number').sort((a,b)=>b.services.fixed.percent-a.services.fixed.percent);
  const territoryRows=regions.map(x=>'<tr><td>'+e(x.region)+'</td><td>'+num(x.services.fixed.percent)+' %</td></tr>').join('');
  return '<div class="home-intel-pair"><article><h3>Expedientes por estado ambiental</h3><p class="home-intel-note">'+num(rows.length)+' expedientes · corte '+e(dateLabel(dc.captured_at))+' · no acredita operación ni inicio de obras.</p>'+bars+'<p><a href="'+url('data-centers/#dc-territorio')+'">Mapa de expedientes</a> · <a href="https://sig.sea.gob.cl/mapadeproyectos/">Fuente SEA</a></p></article><article><h3>Hogares con Internet fijo por región</h3><p class="home-intel-note">Disponibilidad declarada · '+e(territories.reference_period||'')+' · no equivale a cobertura de red.</p><div class="home-region-scroll" tabindex="0" role="region" aria-label="Comparación de Internet fijo por región"><table class="data-table"><thead><tr><th scope="col">Región</th><th scope="col">Hogares</th></tr></thead><tbody>'+territoryRows+'</tbody></table></div><p><a href="'+url('datos/#atlas')+'">Abrir atlas interactivo</a> · <a href="'+e(safe(territories.source_url))+'">'+e(territories.source||'Fuente')+'</a></p></article></div>';
 });
 const procurement=make('home-public-procurement','Compras públicas tecnológicas','Procesos con plazo posterior al momento de consulta y activos en el último corte; confirmar estado en Mercado Público.','licitaciones/','Ver licitaciones');
 editorial.append(procurement);
 lazy(procurement,async()=>{const j=await load('data/purchases.json'),rows=(j.items||[]).filter(x=>x.active_at_last_cut===true&&Date.parse(x.closing_at)>Date.now()).sort((a,b)=>Date.parse(a.closing_at)-Date.parse(b.closing_at));return '<div class="home-intel-pair">'+(rows.slice(0,6).map(x=>line(x.title,(x.procurement_code||'')+' · '+(x.organization||'')+' · Cierre '+dateLabel(x.closing_at),x.url)).join('')||'<p>Sin procesos con cierre futuro identificados en el último corte.</p>')+'</div>';});
 // Keep the interactive archive accessible without downloading all records on the initial view.
 const panel=document.querySelector('#panel-ejecutivo');if(panel)sector.after(panel);
}
enrichHomepage();



function enhanceHomeIntelligence(){
 const editorial=document.querySelector('#editorial-home');if(location.pathname!==root.pathname||!editorial||document.querySelector('#home-calendar-month'))return;
 const number=v=>new Intl.NumberFormat('es-CL',{maximumFractionDigits:2}).format(v);
 const make=(id,title,description,route,label)=>{const s=document.createElement('section');s.id=id;s.className='home-intel-section';s.innerHTML='<div class="section-heading"><div><h2>'+e(title)+'</h2><p>'+e(description)+'</p></div><a href="'+url(route)+'">'+e(label)+'</a></div><div class="home-intel-body"><p class="data-note" role="status">Consultando datos...</p></div>';return s;};
 const mount=(section,fn,lazy=false)=>{const run=()=>Promise.resolve().then(()=>fn(section.querySelector('.home-intel-body'))).catch(()=>{section.querySelector('.home-intel-body').innerHTML='<p class="data-note">Resumen no disponible. Consulta el módulo completo.</p>';});if(lazy&&'IntersectionObserver'in window){const io=new IntersectionObserver(items=>{if(items.some(x=>x.isIntersecting)){io.disconnect();run();}},{rootMargin:'400px'});io.observe(section);}else run();};
 const calendar=make('home-calendar-month','Agenda regulatoria y tecnológica','Sesiones y plazos registrados; la agenda puede cambiar.','calendario/','Abrir calendario completo');
 (document.querySelector('#home-deadlines-monitor')||editorial.querySelector('.premium-editorial-grid')).after(calendar);
 mount(calendar,async body=>{
 const [ev,reg,sectorEvents]=await Promise.all([load('data/events.json'),load('data/regulatory-calendar.json'),load('data/monthly-events.json').catch(()=>({items:[]}))]);
 const seen=new Set();const items=[...(ev.items||[]),...(reg.items||[]),...(sectorEvents.items||[]).filter(x=>['Confirmado','Programado','Plazo legal'].includes(x.status))].map(x=>({...x,date:String(x.event_date||x.date||'').slice(0,10)})).filter(x=>{const key=x.date+'|'+fold(x.title);if(!/^\d{4}-\d{2}-\d{2}$/.test(x.date)||x.agenda_active===false||/cancelad|suspendid/i.test(x.status||'')||seen.has(key))return false;seen.add(key);return true;}).sort((a,b)=>a.date.localeCompare(b.date)||String(a.start_time||'99').localeCompare(String(b.start_time||'99')));
 const currentMonth=today.slice(0,7);const initial=items.find(x=>x.date>=today)?.date.slice(0,7)||currentMonth;let month=items.some(x=>x.date>=today&&x.date.startsWith(currentMonth))?currentMonth:initial,chosen='';
 body.innerHTML='<div class="home-month-toolbar"><button type="button" data-step="-1" class="quiet-button" aria-label="Mes anterior">‹</button><strong id="home-month-label" aria-live="polite"></strong><button type="button" data-step="1" class="quiet-button" aria-label="Mes siguiente">›</button><button type="button" class="quiet-button" data-reset>Hoy</button><label>Tipo <select><option value="">Todos</option><option value="leg">Sesiones legislativas</option><option value="reg">Otros hitos regulatorios</option><option value="sector">Eventos sectoriales</option></select></label></div><div class="home-month-layout"><div class="home-month-grid" aria-label="Días del mes"></div><div class="home-month-events" aria-live="polite"></div></div><p class="data-note">Los días marcados contienen eventos registrados; un día vacío no acredita ausencia de actividad. Las fechas calculadas deben confirmarse.</p>';
 const grid=body.querySelector('.home-month-grid'),list=body.querySelector('.home-month-events'),sel=body.querySelector('select');
 const filtered=()=>items.filter(x=>x.date.startsWith(month)&&(!sel.value||(sel.value==='sector'?x.event_category==='sectorial':sel.value==='leg'?!!x.event_date:!x.event_date&&x.event_category!=='sectorial')));
 function drawList(){const rows=filtered().filter(x=>!chosen||x.date===chosen);list.innerHTML='<h3>'+e(chosen?dateLabel(chosen):'Hitos del mes')+'</h3>'+(rows.map(x=>'<article class="home-intel-line"><p>'+e(dateLabel(x.date)+' · '+(x.start_time?x.start_time+' h · ':'')+(x.kind||x.event_type||'Hito')+' · '+(x.organization||''))+'</p><h3><a href="'+e(safe(x.url))+'">'+e(x.title)+'</a></h3><p>'+e(x.date_basis==='calculated'?'Fecha calculada; cumplimiento no confirmado.':x.status||'Fecha registrada')+'</p></article>').join('')||'<p class="data-note">No hay hitos registrados en esta selección.</p>');}
 function draw(){const [y,m]=month.split('-').map(Number),first=new Date(Date.UTC(y,m-1,1)),offset=(first.getUTCDay()+6)%7,days=new Date(Date.UTC(y,m,0)).getUTCDate();body.querySelector('#home-month-label').textContent=new Intl.DateTimeFormat('es-CL',{month:'long',year:'numeric',timeZone:'UTC'}).format(first);grid.replaceChildren();for(const d of ['Lun','Mar','Mié','Jue','Vie','Sáb','Dom']){const h=document.createElement('span');h.className='home-month-dayname';h.textContent=d;grid.append(h);}for(let i=0;i<offset;i++){const pad=document.createElement('span');pad.setAttribute('aria-hidden','true');grid.append(pad);}const rows=filtered();for(let n=1;n<=days;n++){const date=month+'-'+String(n).padStart(2,'0'),count=rows.filter(x=>x.date===date).length;const b=document.createElement('button');b.type='button';b.className='home-month-day'+(count?' has-events':'');b.setAttribute('aria-pressed',String(date===chosen));b.setAttribute('aria-label',dateLabel(date)+', '+count+' hitos registrados');if(date===today)b.setAttribute('aria-current','date');b.innerHTML='<strong>'+n+'</strong>'+(count?'<small>'+count+'</small>':'');b.onclick=()=>{chosen=chosen===date?'':date;draw();};grid.append(b);}drawList();}
 body.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>{let [y,m]=month.split('-').map(Number);month=new Date(Date.UTC(y,m-1+Number(b.dataset.step),1)).toISOString().slice(0,7);chosen='';draw();});body.querySelector('[data-reset]').onclick=()=>{month=currentMonth;chosen='';draw();};sel.onchange=()=>{chosen='';draw();};draw();
 },true);
 const monthlyEvents=make('home-monthly-events','Eventos del mes','Encuentros, seminarios y actividades del ecosistema digital.','calendario/','Ver calendario completo');
 calendar.after(monthlyEvents);
 mount(monthlyEvents,async body=>{
  const data=await load('data/monthly-events.json'),rows=(data.items||[]).filter(x=>x.date&&x.url&&x.event_category==='sectorial'&&['Confirmado','Programado'].includes(x.status));
  const current=today.slice(0,7);const months=[...new Set([current,...rows.filter(x=>x.date>=today).map(x=>x.date.slice(0,7))])].sort();
  let month=rows.some(x=>x.date>=today&&x.date.startsWith(current))?current:months.find(m=>m>current)||current;
  const label=m=>new Intl.DateTimeFormat('es-CL',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(m+'-15T12:00:00Z'));
  body.innerHTML='<div class="monthly-events-toolbar"><label>Mes <select aria-label="Mes de eventos">'+months.map(m=>'<option value="'+e(m)+'">'+e(label(m))+'</option>').join('')+'</select></label><a class="quiet-button monthly-calendar-link" href="'+url('calendario/')+'">Ver mes en el calendario</a></div><div class="monthly-event-grid"></div><p class="data-note">Fechas publicadas por los organizadores. Confirma inscripción y posibles cambios en la convocatoria.</p>';
  const select=body.querySelector('select');select.value=month;
  function draw(){month=select.value;body.querySelector('.monthly-calendar-link').href=url('calendario/?event-month='+month);const visible=rows.filter(x=>x.date.startsWith(month)).sort((a,b)=>a.date.localeCompare(b.date)||String(a.start_time||'99').localeCompare(String(b.start_time||'99')));body.querySelector('.monthly-event-grid').innerHTML=visible.map(x=>'<article class="monthly-event-card"><div class="monthly-event-date"><strong>'+e(x.date.slice(8,10))+'</strong><small>'+e(label(month).split(' ')[0])+'</small></div><div><p class="weekly-meta">'+e(x.sector+' · '+x.kind)+'</p><h3><a href="'+e(safe(x.url))+'">'+e(x.title)+'</a></h3><p>'+e([x.organization,x.start_time?x.start_time+' h':null,x.venue,x.access,x.status].filter(Boolean).join(' · '))+'</p><a href="'+e(safe(x.url))+'">Convocatoria original ↗</a></div></article>').join('')||'<p class="data-note">Aún no hay convocatorias verificadas para este mes.</p>';}
  select.onchange=draw;draw();
 },true);
 const rules=make('home-regulatory-status','Estado de implementación normativa','Estados documentados en las fuentes: publicación, vigencia diferida, proyecto y consulta. No es una certificación de cumplimiento.','obligaciones/','Consultar obligaciones');
 calendar.after(rules);
 const intel=()=>load('data/sector-intelligence.json');
 mount(rules,async body=>{const [j,response]=await Promise.all([intel(),fetch(url('ciberseguridad/'))]);if(!response.ok)throw Error('sector');const doc=new DOMParser().parseFromString(await response.text(),'text/html');const cyber=[...doc.querySelectorAll('.reg-framework .reg-item')].map(x=>({id:'',title:x.querySelector('h3')?.textContent,status:x.querySelector('p strong')?.textContent,summary:[...x.querySelectorAll('p')].at(-1)?.textContent,url:x.querySelector('a')?.href})).filter(x=>x.title&&x.status&&x.url);
 const ai=(j.ai_framework||[]).filter(x=>/21\.719|21\.855|16821|15869/.test(x.id||'')).slice(0,4);
 const selected=[...ai,...cyber.filter(x=>/21\.663|MFA|Res\. 187/.test(x.title)).slice(0,4)];
 const statusClass=s=>/no es obligación|consulta|diferida|calculado|trámite|no confirmado/i.test(s)?'pending':/publicad|obligación legal/i.test(s)?'published':'neutral';
 body.innerHTML='<div class="home-intel-sector-grid">'+selected.map(x=>'<article class="home-intel-sector"><span class="home-rule-status '+statusClass(x.status)+'">'+e(x.status)+'</span><h3><a href="'+e(safe(x.url))+'">'+e([x.id,x.title].filter(Boolean).join(' · '))+'</a></h3><p class="home-intel-note">'+e(String(x.summary||'').slice(0,360))+(String(x.summary||'').length>360?'…':'')+'</p>'+(x.deadline?'<p class="home-intel-note">Hito: '+e(x.deadline)+'</p>':'')+'<a class="home-intel-more" href="'+e(safe(x.url))+'">Fuente oficial →</a></article>').join('')+'</div>';
 },true);
 const business=make('home-business-monitor','Inteligencia empresarial e inversiones','Carteras potenciales, movimientos corporativos y empleo sectorial, con universo y período de referencia.','inteligencia-empresarial/','Abrir inteligencia empresarial');
 (document.querySelector('#home-sector-monitor')||rules).after(business);
 mount(business,async body=>{const j=await intel(),inv=j.investment||{},employment=j.employment||{},tech=inv.sectors?.find(x=>/tecnolog/i.test(x.label));const metrics=[];
 if(tech&&typeof tech.value==='number')metrics.push('<article class="home-intel-stat"><h3>Cartera potencial de servicios globales y tecnología</h3><strong>US$ '+number(tech.value)+' millones</strong><p>'+e(inv.period)+' · '+e(inv.note)+'</p><small><a href="'+e(safe(inv.source_url))+'">Ministerio de Economía / InvestChile</a></small></article>');
 if(typeof employment.value==='number')metrics.push('<article class="home-intel-stat"><h3>Ocupados en información y comunicaciones</h3><strong>'+number(employment.value)+' %</strong><p>'+e(employment.period)+' · '+e(employment.note)+'</p><small><a href="'+e(safe(employment.source_url))+'">INE</a></small></article>');
 const movement=(j.movements||[]).slice(0,4).map(x=>'<article class="home-intel-line"><p>'+e(x.date+' · '+x.kind)+'</p><h3><a href="'+e(safe(x.url))+'">'+e(x.title)+'</a></h3><p>'+e(x.note)+'</p></article>').join('');
 const benchmark=(j.datacenter_public_benchmark?.metrics||[]).filter(x=>['gps-chile','cbre-scl','cbre-vacancy'].includes(x.id));
 const bench=benchmark.map(x=>'<article class="home-intel-stat"><h3>'+e(x.title)+'</h3><strong>'+number(x.value)+' '+e(x.unit)+'</strong><p>'+e(x.period)+' · '+e(x.note)+'</p><small><a href="'+e(safe(x.url))+'">'+e(x.source)+'</a></small></article>').join('');
 body.innerHTML='<div class="home-intel-pair">'+metrics.join('')+'</div><h3>Movimientos empresariales documentados</h3><div class="home-intel-pair">'+movement+'</div><h3>Referencias públicas de infraestructura digital</h3><p class="data-note">Los universos y fechas de GPS Property y CBRE son distintos. No deben sumarse ni compararse como series homogéneas.</p><div class="home-intel-stat-grid">'+bench+'</div>';
 },true);
 const map=make('home-territory-map','Mapa digital de Chile','Hogares con disponibilidad declarada de conexión a Internet, por región. Censo 2024.','datos/#atlas','Explorar atlas');
 (document.querySelector('#home-infrastructure')||business).after(map);
 mount(map,async body=>{const [stats,geo]=await Promise.all([load('data/statistics.json'),load('data/territories.geojson')]);const regions=stats.territories?.regions||[];const lookup=new Map(regions.map(x=>[String(x.region_code||x.territory_code).padStart(2,'0'),x]));const shape=new Map();
 const rings=f=>f.geometry?.type==='Polygon'?[f.geometry.coordinates]:f.geometry?.type==='MultiPolygon'?f.geometry.coordinates:[];
 const px=x=>((x+77)*15+12).toFixed(1),py=y=>((-17-y)*15+12).toFixed(1);
 for(const f of geo.features||[]){const key=String(f.properties?.cut_reg||'').padStart(2,'0');if(!lookup.has(key))continue;for(const poly of rings(f)){if(!poly[0]?.every(p=>p[0]>=-77&&p[0]<=-65&&p[1]>=-57&&p[1]<=-17))continue;const d=poly.map(r=>r.map((p,i)=>(i?'L':'M')+px(p[0])+' '+py(p[1])).join(' ')+' Z').join(' ');shape.set(key,(shape.get(key)||'')+d+' ');}}
 body.innerHTML='<div class="home-map-controls"><label>Tipo de conexión <select><option value="fixed">Internet fijo</option><option value="mobile">Internet móvil</option><option value="satellite">Internet satelital</option></select></label><label>Región <select class="home-map-region"></select></label></div><div class="home-map-layout"><div class="home-map-canvas"><svg viewBox="0 0 205 625" role="group" aria-label="Mapa regional de Chile continental"></svg><div class="home-map-legend"></div></div><article class="home-intel-sector home-map-detail" aria-live="polite"></article></div><p class="data-note">Geometría comunal simplificada agrupada por región. Vista continental; no incluye territorios insulares alejados. Los valores son regionales, no comunales. Fuente: <a href="'+e(safe(stats.territories?.source_url))+'">'+e(stats.territories?.source||'INE')+'</a> · '+e(stats.territories?.reference_period||'2024')+'.</p>';
 const select=body.querySelector('select'),rs=body.querySelector('.home-map-region'),svg=body.querySelector('svg'),detail=body.querySelector('.home-map-detail');let key=lookup.keys().next().value;
 for(const [k,x] of lookup)rs.add(new Option(x.region,k));rs.value=key;
 const colors=['#E7EDF3','#A7D9D1','#65B6AC','#217E7E','#0F4C59'];const thresholds=[20,40,60,80];
 const color=v=>typeof v!=='number'?'#A0A8B4':colors[thresholds.filter(x=>v>=x).length];
 function draw(){const service=select.value;svg.innerHTML=[...shape].map(([k,d])=>{const x=lookup.get(k),v=x.services?.[service]?.percent;return '<path d="'+d+'" fill="'+color(v)+'" fill-rule="evenodd" stroke="'+(k===key?'#C3A16B':'#718896')+'" stroke-width="'+(k===key?'1.6':'.35')+'" data-region="'+k+'" role="button" tabindex="0" aria-label="'+e(x.region+': '+(typeof v==='number'?number(v)+' %':'sin dato'))+'" aria-pressed="'+(k===key)+'"><title>'+e(x.region)+'</title></path>';}).join('');
 body.querySelector('.home-map-legend').innerHTML=['0–<20 %','20–<40 %','40–<60 %','60–<80 %','80–100 %','Sin dato'].map((v,i)=>'<span><i style="background:'+(colors[i]||'#A0A8B4')+'"></i>'+e(v)+'</span>').join('');
 const r=lookup.get(key),v=r?.services?.[service];detail.innerHTML='<h3>'+e(r?.region||'Selecciona una región')+'</h3><strong class="home-map-value">'+(typeof v?.percent==='number'?number(v.percent)+' %':'Sin dato')+'</strong><p>'+e(select.options[select.selectedIndex].text)+'</p><p class="home-intel-note">'+(typeof v?.yes==='number'?number(v.yes)+' hogares con disponibilidad declarada, de '+number(v.total)+' hogares de referencia.':'Sin observaciones disponibles.')+'</p><p class="home-intel-note">Período: '+e(stats.territories?.reference_period||'2024')+'</p><a href="'+url('territorio/')+'">Fichas territoriales →</a>';
 svg.querySelectorAll('[data-region]').forEach(p=>{const choose=()=>{key=p.dataset.region;rs.value=key;draw();};p.onclick=choose;p.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();choose();svg.querySelector('[data-region="'+key+'"]')?.focus();}};});}
 select.onchange=draw;rs.onchange=()=>{key=rs.value;draw();};draw();
 },true);
 // Link additional coverage of the same identifiable event, without discarding the original source.
 const news=[...editorial.querySelectorAll('.ts-editorial-item')];
 const signature=t=>{t=fold(t);if(/apple/.test(t)&&/fne|fiscalia nacional economica/.test(t)&&/abuso|requerimiento|multa/.test(t))return 'fne-apple-abuso';return '';};
 const groups=new Map();for(const card of news){const a=card.querySelector('h3 a');if(!a)continue;const sig=signature(a.textContent);if(!sig)continue;if(!groups.has(sig)){groups.set(sig,card);continue;}const first=groups.get(sig);let related=first.querySelector('.home-related-sources');if(!related){related=document.createElement('details');related.className='home-related-sources';related.innerHTML='<summary>Otras fuentes sobre este acontecimiento</summary>';first.append(related);}const p=document.createElement('p'),copy=a.cloneNode(true);p.append(copy);related.append(p);card.classList.add('home-related-duplicate');const note=document.createElement('p');note.className='home-intel-note';note.textContent='Cobertura relacionada: agrupada con la noticia principal. ';const link=document.createElement('a');if(!first.id)first.id='home-event-'+sig;link.href='#'+first.id;link.textContent='Ver fuentes agrupadas';note.append(link);card.append(note);}
}
enhanceHomeIntelligence();

})();

/* Dark Signal shared document archive tools. Data remains in the existing static records. */
(()=>{
 const route=location.pathname.split('/').filter(Boolean).at(-1)||'';
 const names=['biblioteca','obligaciones','oiv','homologaciones','buscar','reportes','boletin-oficial','contraloria-reglamentos','voces','fuentes','metodologia','licitaciones','comparador','dashboard','calendario'];
 if(!names.includes(route))return;
 const main=document.querySelector('main');if(!main)return;main.classList.add('ds-workspace');main.dataset.workspace=route;
 const fold=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const label=(text,child)=>{const el=document.createElement('label');el.append(document.createTextNode(text),child);return el};
 const tables=main.querySelectorAll('.table-scroll');for(const [i,t] of [...tables].entries()){if(!t.hasAttribute('tabindex'))t.tabIndex=0;if(!t.hasAttribute('role'))t.setAttribute('role','region');if(!t.hasAttribute('aria-label'))t.setAttribute('aria-label','Tabla desplazable '+(i+1))}
 if(route==='buscar'){
  const original=document.getElementById('search'),result=document.getElementById('global-results');if(!original||!result)return;
  const form=document.createElement('form');form.className='ds-archive-tools';const input=document.createElement('input');input.type='search';input.placeholder='Ley, proyecto, entidad, indicador...';input.value=original.value||new URLSearchParams(location.search).get('q')||'';input.setAttribute('aria-label','Consulta de búsqueda');
  const submit=document.createElement('button');submit.type='submit';submit.className='quiet-button';submit.textContent='Buscar';
  form.append(label('Consulta',input),submit);result.before(form);
  form.onsubmit=ev=>{ev.preventDefault();original.value=input.value;original.dispatchEvent(new Event('input',{bubbles:true}));};return;
 }
 const selectors={'boletin-oficial':'.weekly-card','contraloria-reglamentos':'.cgr-card','voces':'table tbody tr'};
 if(!selectors[route])return;
 const rows=[...main.querySelectorAll(selectors[route])];if(!rows.length)return;
 const tools=document.createElement('div');tools.className='ds-archive-tools';const input=document.createElement('input');input.type='search';input.placeholder='Buscar en los documentos de esta página';input.value=new URLSearchParams(location.search).get('archivo')||'';
 const status=document.createElement('span');status.setAttribute('role','status');const clear=document.createElement('button');clear.type='button';clear.className='quiet-button';clear.textContent='Limpiar';tools.append(label('Buscar en el archivo',input),clear,status);
 const target=route==='boletin-oficial'?main.querySelector('section[id^="mes-"]'):route==='voces'?main.querySelector('.table-scroll'):main.querySelector('.weekly-list');if(!target)return;target.before(tools);
 const update=()=>{let n=0;for(const r of rows){r.hidden=!fold(r.textContent).includes(fold(input.value));if(!r.hidden)n++;}if(route==='boletin-oficial')for(const sec of main.querySelectorAll('section[id^="mes-"]'))sec.hidden=!!input.value&&!sec.querySelector('.weekly-card:not([hidden])');status.textContent=n+' de '+rows.length+' registros de esta página';const u=new URL(location.href);if(input.value)u.searchParams.set('archivo',input.value);else u.searchParams.delete('archivo');history.replaceState(history.state,'',u)};
 input.oninput=update;clear.onclick=()=>{input.value='';update()};update();
})();
