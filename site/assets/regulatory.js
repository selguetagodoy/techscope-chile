(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const view = document.body.dataset.regulatoryView;
  const escapeHTML = value => String(value == null ? "" : value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  const normalize = value => String(value || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const dateLabel = value => {
    if (!value) return "Sin fecha informada";
    const raw = String(value).slice(0, 10);
    const d = new Date(raw + "T12:00:00Z");
    return Number.isNaN(d.getTime()) ? raw : new Intl.DateTimeFormat("es-CL", {timeZone:"America/Santiago",day:"2-digit",month:"short",year:"numeric"}).format(d);
  };
  const today = () => new Intl.DateTimeFormat("en-CA", {timeZone:"America/Santiago",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
  const safeCell = value => {
    const raw = String(value == null ? "" : value);
    const safe = /^[=+\-@]/.test(raw.trimStart()) ? "'" + raw : raw;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const downloadCSV = (filename, headers, rows) => {
    const csv = [headers, ...rows].map(row => row.map(safeCell).join(",")).join("\r\n");
    const link = document.createElement("a");
    const url = URL.createObjectURL(new Blob(["\ufeff", csv], {type:"text/csv;charset=utf-8"}));
    link.href = url; link.download = filename; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const readJSON = async path => {
    const script = document.querySelector('script[src*="assets/regulatory.js"]');
    const root = new URL("../", script.src);
    const response = await fetch(new URL(path, root), {cache:"no-store"});
    if (!response.ok) throw new Error("No se pudo leer " + path + " (" + response.status + ")");
    return response.json();
  };
  const distinct = (items, field) => [...new Set(items.map(x => x[field]).filter(Boolean))].sort((a,b) => String(a).localeCompare(String(b), "es"));
  const setOptions = (element, values, firstLabel) => {
    for (const value of values) {
      const option = document.createElement("option"); option.value = value; option.textContent = value; element.appendChild(option);
    }
    element.setAttribute("aria-label", firstLabel);
  };
  const persistFilters = () => {
    const params = new URLSearchParams(location.search);
    for (const id of ["reg-query","reg-type","reg-sector","reg-status","reg-group","reg-resolution","reg-stage","reg-period","reg-month","agenda-category","agenda-observatory","agenda-region","agenda-org","agenda-status"]) {
      const element = $(id); if (!element) continue;
      if (element.value) params.set(id, element.value); else params.delete(id);
    }
    if($( "reg-month"))params.delete("event-month");
    history.replaceState(null, "", location.pathname + (params.size ? "?" + params.toString() : ""));
  };
  const restoreFilters = () => {
    const params = new URLSearchParams(location.search);
    for (const id of ["reg-query","reg-type","reg-sector","reg-status","reg-group","reg-resolution","reg-stage","reg-period","reg-month","agenda-category","agenda-observatory","agenda-region","agenda-org","agenda-status"]) {
      const element = $(id); if (element && params.has(id)) element.value = params.get(id);
    }
  };
  const filters = document.querySelector('.reg-filters');
  if(filters){
    const ids=[...filters.querySelectorAll('input,select')];
    const reset=document.createElement('button');reset.type='button';reset.className='quiet-button reg-reset';reset.textContent='Limpiar filtros';
    reset.addEventListener('click',()=>{[...filters.querySelectorAll("input,select")].forEach(el=>{el.value=el.id==='reg-month'?today().slice(0,7):el.id==='reg-period'?'7':''});persistFilters();ids[0]?.dispatchEvent(new Event('change',{bubbles:true}));});
    filters.append(reset);
  }
  document.querySelectorAll('.regulatory-table').forEach(table=>{
    const wrap=table.closest('.table-scroll');if(wrap){wrap.setAttribute('tabindex','0');wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Tabla regulatoria desplazable');}
    table.querySelectorAll('thead th').forEach(th=>th.scope='col');
  });
  const matches = (row, fields, query) => !query || normalize(fields.map(k => row[k] || "").join(" ")).includes(query);
  const link = (url, label) => url ? '<a href="' + escapeHTML(url) + '" target="_blank" rel="noopener noreferrer">' + escapeHTML(label) + ' ↗</a>' : "No disponible";
  const wire = (ids, render) => ids.filter(id => $(id)).forEach(id => {
    $(id).addEventListener("input", () => { persistFilters(); render(); });
    $(id).addEventListener("change", () => { persistFilters(); render(); });
  });

  function workspace(doc,items,filtered,field,label,unit){
    const panel=document.querySelector('.regulatory-panel'),form=document.querySelector('.reg-filters');if(!panel||!form)return;
    const overview=document.createElement('section');overview.className='ds-reg-overview';overview.setAttribute('aria-label','Resumen del universo documental');
    const group=document.createElement('div');group.className='ds-reg-facets';
    const metrics=document.createElement('div');metrics.className='ds-reg-metrics';
    const head=document.createElement('h3');head.textContent=label;
    const info=document.createElement('p');info.className='data-note';info.textContent='Conteo de '+unit+' en el archivo publicado; no representa cobertura exhaustiva ni cumplimiento.';
    overview.append(metrics,head,info,group);form.before(overview);
    const controls=document.createElement('div');controls.className='ds-reg-actions';
    const json=document.createElement('button');json.className='quiet-button';json.type='button';json.textContent='JSON filtrado';
    const share=document.createElement('button');share.className='quiet-button';share.type='button';share.textContent='Copiar enlace';
    const feedback=document.createElement('span');feedback.setAttribute('role','status');controls.append(json,share,feedback);form.after(controls);
    json.onclick=()=>{const rows=filtered();const href=URL.createObjectURL(new Blob([JSON.stringify({source_generated_at:doc.generated_at||null,source_verified_on:doc.verified_on||null,selection_count:rows.length,items:rows},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=href;a.download='techscope-'+view+'-seleccion.json';a.click();setTimeout(()=>URL.revokeObjectURL(href),2000)};
    share.onclick=async()=>{try{await navigator.clipboard.writeText(location.href);feedback.textContent='Enlace copiado.'}catch{feedback.textContent='Copia la dirección del navegador.'}};
    const select=form.querySelector('#'+({instrument_type:'reg-type',subject_group:'reg-group',sector:'reg-sector'}[field]));
    const counts=new Map();for(const x of items){const v=x[field];if(v)counts.set(v,(counts.get(v)||0)+1);}
    for(const [key,n] of [...counts].sort((a,b)=>b[1]-a[1]).slice(0,8)){
      const b=document.createElement('button');b.type='button';b.className='ds-reg-facet';b.setAttribute('aria-pressed','false');
      const name=document.createElement('span');name.textContent=key;const val=document.createElement('strong');val.textContent=n.toLocaleString('es-CL');
      const rail=document.createElement('span');rail.className='ds-reg-rail';rail.setAttribute('aria-hidden','true');const fill=document.createElement('i');fill.style.width=(100*n/Math.max(1,items.length))+'%';rail.append(fill);b.append(name,val,rail);
      b.onclick=()=>{if(select){select.value=select.value===key?'':key;select.dispatchEvent(new Event('change',{bubbles:true}));}};b.dataset.value=key;group.append(b);
    }
    const update=()=>{const n=filtered().length;metrics.replaceChildren();for(const [title,val] of [['Universo del archivo',items.length.toLocaleString('es-CL')],['Selección actual',n.toLocaleString('es-CL')],['Categorías',counts.size.toLocaleString('es-CL')]]){const div=document.createElement('div');const small=document.createElement('span');small.textContent=title;const strong=document.createElement('strong');strong.textContent=val;div.append(small,strong);metrics.append(div);}for(const b of group.querySelectorAll('button'))b.setAttribute('aria-pressed',String(select?.value===b.dataset.value));json.disabled=!n;};
    form.addEventListener('input',update);form.addEventListener('change',update);update();
  }
  async function library() {
    const doc = await readJSON("data/regulatory-library.json"), items = doc.items || [];
    setOptions($("reg-type"), distinct(items, "instrument_type"), "Tipo de instrumento");
    setOptions($("reg-sector"), distinct(items, "sector"), "Observatorio");
    setOptions($("reg-status"), distinct(items, "status"), "Estado normativo");
    restoreFilters();
    const filtered = () => {
      const q = normalize($("reg-query").value);
      return items.filter(x => matches(x, ["id","instrument_id","instrument_number","title","authority","sector","status","summary","scope","related_instruments","subjects"], q)
        && (!$("reg-type").value || x.instrument_type === $("reg-type").value)
        && (!$("reg-sector").value || x.sector === $("reg-sector").value)
        && (!$("reg-status").value || x.status === $("reg-status").value))
        .sort((a,b) => {
          const exact = x => normalize(x.instrument_number) === q || normalize(x.id) === q;
          return Number(exact(b)) - Number(exact(a)) || String(b.publication_date || "").localeCompare(String(a.publication_date || ""));
        });
    };
    const render = () => {
      const rows = filtered(); $("reg-meta").textContent = rows.length + " de " + items.length + " instrumentos · última revisión " + (doc.verified_on || "no informada");
      $("reg-results").innerHTML = rows.length ? rows.map(x => {
        const related = (x.related_instruments || []).length ? '<small>Relacionados: ' + escapeHTML(x.related_instruments.join(" · ")) + '</small>' : "";
        const subjects = (x.subjects || []).join(" · ") || x.scope || "No detallado";
        const dates = (x.publication_date ? "Publicado: " + dateLabel(x.publication_date) : (x.reference_date ? "Fecha de referencia: " + dateLabel(x.reference_date) : "Publicación no confirmada")) + (x.effective_date ? "<small>Vigencia: " + dateLabel(x.effective_date) + "</small>" : "");
        return '<tr><td>' + dates + '<small>' + escapeHTML(x.date_label || "Fecha de referencia") + '</small></td><td><strong>' + escapeHTML(x.instrument_number) + '</strong><br>' + escapeHTML(x.title) + '<small>' + escapeHTML(x.instrument_type) + '</small></td><td>' + escapeHTML(x.authority) + '<small>' + escapeHTML(subjects) + '</small>' + related + '</td><td><strong>' + escapeHTML(x.status) + '</strong><small>' + escapeHTML(x.validation_status || "") + '</small></td><td>' + link(x.url, "Fuente oficial") + (x.verified_on ? '<small>Verificada: ' + escapeHTML(x.verified_on) + '</small>' : '') + '</td></tr>';
      }).join("") : '<tr><td colspan="5"><p class="empty-state">No hay instrumentos que coincidan con la búsqueda.</p></td></tr>';
    };
    workspace(doc,items,filtered,"instrument_type","Distribución por tipo de instrumento","instrumentos");
    wire(["reg-query","reg-type","reg-sector","reg-status"], render);
    $("reg-export").onclick = () => downloadCSV("techscope-biblioteca-normativa.csv", ["id","numero","tipo","titulo","autoridad","publicacion","vigencia","estado","sector","sujetos","normas_relacionadas","fuente"], filtered().map(x => [x.id,x.instrument_number,x.instrument_type,x.title,x.authority,x.publication_date,x.effective_date,x.status,x.sector,(x.subjects||[]).join(" | "),(x.related_instruments||[]).join(" | "),x.url]));
    render();
  }

  async function obligations() {
    const doc = await readJSON("data/cyber-obligations.json"), items = doc.items || [];
    setOptions($("reg-group"), distinct(items,"subject_group"), "Categoría de sujeto");
    setOptions($("reg-sector"), distinct(items,"sector"), "Materia");
    setOptions($("reg-status"), distinct(items,"status"), "Estado");
    restoreFilters();
    const filtered = () => {
      const q = normalize($("reg-query").value);
      return items.filter(x => matches(x,["id","obligation","subjects","subject_group","legal_basis","deadline","authority","status","detail","trigger","sector"],q)
        && (!$("reg-group").value || x.subject_group === $("reg-group").value)
        && (!$("reg-sector").value || x.sector === $("reg-sector").value)
        && (!$("reg-status").value || x.status === $("reg-status").value))
        .sort((a,b) => String(a.subject_group || "").localeCompare(String(b.subject_group || "")) || String(a.obligation || "").localeCompare(String(b.obligation || ""),"es"));
    };
    const render = () => {
      const rows=filtered(); $("reg-meta").textContent=rows.length+" de "+items.length+" obligaciones · ley y reglamentos identificados por artículo";
      $("reg-results").innerHTML=rows.length ? rows.map(x => '<article class="obligation-card"><div class="obligation-top"><span class="source-badge">'+escapeHTML(x.subject_group||"Ámbito")+'</span><strong>'+escapeHTML(x.deadline||"Plazo no informado")+'</strong></div><h3>'+escapeHTML(x.obligation)+'</h3><dl><div><dt>Sujetos obligados</dt><dd>'+escapeHTML(x.subjects||"No detallado")+'</dd></div><div><dt>Fundamento jurídico</dt><dd>'+escapeHTML(x.legal_basis||"No informado")+'</dd></div><div><dt>Autoridad</dt><dd>'+escapeHTML(x.authority||"No informada")+'</dd></div><div><dt>Estado</dt><dd>'+escapeHTML(x.status||"Por verificar")+'</dd></div></dl><p>'+escapeHTML(x.detail||"")+'</p>'+(x.trigger?'<p class="data-note"><strong>Aplicación:</strong> '+escapeHTML(x.trigger)+'</p>':'')+'<p>'+link(x.source_url,"Consultar fundamento oficial")+'</p></article>').join("") : '<p class="empty-state">No hay obligaciones que coincidan con los filtros.</p>';
    };
    workspace(doc,items,filtered,"subject_group","Distribución por categoría de sujeto","fichas de obligaciones");
    wire(["reg-query","reg-group","reg-sector","reg-status"],render);
    $("reg-export").onclick=()=>downloadCSV("techscope-obligaciones-ciberseguridad.csv",["id","obligacion","sujetos","categoria","fundamento","plazo","autoridad","estado","detalle","condicion","fuente"],filtered().map(x=>[x.id,x.obligation,x.subjects,x.subject_group,x.legal_basis,x.deadline,x.authority,x.status,x.detail,x.trigger,x.source_url]));
    render();
  }

  async function oiv() {
    const doc = await readJSON("data/oiv-register.json"), items=doc.items||[];
    const stages=doc.stage_counts||{};
    $("oiv-kpis").innerHTML='<div><span>Registros de resoluciones</span><strong>'+Number(doc.record_count||items.length).toLocaleString("es-CL")+'</strong></div><div><span>Denominaciones únicas detectadas</span><strong>'+Number(doc.unique_names||0).toLocaleString("es-CL")+'</strong></div><div><span>Procedimiento 1</span><strong>'+Number(stages["1"]||0).toLocaleString("es-CL")+'</strong></div><div><span>Procedimiento 2</span><strong>'+Number(stages["2"]||0).toLocaleString("es-CL")+'</strong></div>';
    setOptions($("reg-sector"),distinct(items,"sector"),"Sector");
    setOptions($("reg-resolution"),distinct(items,"resolution"),"Resolución");
    setOptions($("reg-status"),distinct(items,"status"),"Estado");
    restoreFilters();
    let page=1; const pageSize=50;
    const filtered=()=> {
      const q=normalize($("reg-query").value);
      return items.filter(x=>matches(x,["name","sector","resolution","status"],q)
       && (!$("reg-sector").value||x.sector===$("reg-sector").value)
       && (!$("reg-resolution").value||x.resolution===$("reg-resolution").value)
       && (!$("reg-stage").value||String(x.stage)===$("reg-stage").value)
       && (!$("reg-status").value||x.status===$("reg-status").value))
       .sort((a,b)=>String(a.name||"").localeCompare(String(b.name||""),"es")||Number(a.stage)-Number(b.stage));
    };
    const render=()=>{
      const rows=filtered(),pages=Math.max(1,Math.ceil(rows.length/pageSize));page=Math.min(page,pages);
      $("reg-meta").textContent=rows.length.toLocaleString("es-CL")+" registros visibles de "+items.length.toLocaleString("es-CL")+" · etapa, resolución y página verificables";
      const visible=rows.slice((page-1)*pageSize,page*pageSize);
      $("reg-results").innerHTML=visible.length?visible.map(x=>'<tr><td><strong>'+escapeHTML(x.name)+'</strong></td><td>'+escapeHTML(x.sector)+'</td><td>Procedimiento '+escapeHTML(x.stage)+'</td><td>'+escapeHTML(x.resolution)+'<small>'+dateLabel(x.resolution_date)+'</small></td><td>'+escapeHTML(x.status)+'</td><td>'+link(x.resolution_url+(x.source_page?"#page="+x.source_page:""),"Resolución · pág. "+x.source_page)+'<small>Posición en nómina: '+escapeHTML(x.source_list_number)+"</small></td></tr>").join(""):'<tr><td colspan="6"><p class="empty-state">No hay registros que coincidan con los filtros.</p></td></tr>';
      const nav=$("reg-pagination");nav.replaceChildren();
      if(pages>1){const prev=document.createElement("button");prev.type="button";prev.className="quiet-button";prev.textContent="Anterior";prev.disabled=page===1;prev.onclick=()=>{page--;render();};const info=document.createElement("span");info.textContent="Página "+page+" de "+pages;const next=document.createElement("button");next.type="button";next.className="quiet-button";next.textContent="Siguiente";next.disabled=page===pages;next.onclick=()=>{page++;render();};nav.append(prev,info,next);}
    };
    workspace(doc,items,filtered,"sector","Distribución de registros por sector","registros de resoluciones (no entidades únicas)");
    wire(["reg-query","reg-sector","reg-resolution","reg-stage","reg-status"],()=>{page=1;render();});
    $("reg-export").onclick=()=>downloadCSV("techscope-registro-oiv.csv",["nombre","sector","procedimiento","resolucion","fecha_resolucion","estado","pagina","posicion_nomina","fuente"],filtered().map(x=>[x.name,x.sector,x.stage,x.resolution,x.resolution_date,x.status,x.source_page,x.source_list_number,x.resolution_url]));
    render();
  }

  async function calendar() {
    const [doc,historyDoc,sectorDoc,agendaDoc]=await Promise.all([readJSON("data/regulatory-calendar.json"),readJSON("data/regulatory-calendar-history.json"),readJSON("data/monthly-events.json").catch(()=>({items:[]})),readJSON("data/events.json").catch(()=>({items:[]}))]);
    const seen=new Set();const items=[...(sectorDoc.items||[]),...(doc.items||[]),...(historyDoc.items||[]),...(agendaDoc.items||[]).filter(x=>x.agenda_active!==false&&!/cancelad|suspendid/i.test(x.status||"")).map(x=>({...x,date:String(x.event_date||x.date||"").slice(0,10),kind:x.commission?"Sesión legislativa":x.kind||"Actividad institucional",date_basis:"explicit",evidence:x.summary||x.citation||""}))].filter(x=>{const title=normalize(x.title);const sameSpectrumHearing=/audiencia publica/.test(title)&&/556-25/.test(title)&&/espectro/.test(title)&&String(x.url||"").includes("causa-rol-nc-n-556-25");const key=x.date+"|"+(sameSpectrumHearing?"tdlc-nc-556-25-audiencia":title);if(!x.date||seen.has(key))return false;seen.add(key);return true});
    const categories=["Legislativo","Regulatorio","Político e institucional","Judicial y libre competencia","Eventos empresariales y gremiales","Inversiones y economía","Investigación y academia","Formación y capacitación","Consultas públicas","Convocatorias y licitaciones"];
    function category(x){if(x.category)return x.category;const k=normalize(x.kind);return /sesion|legislativ|comision/.test(k)?"Legislativo":/consulta/.test(k)?"Consultas públicas":/licitacion|concurso|convocatoria/.test(k)?"Convocatorias y licitaciones":"Regulatorio";}
    items.forEach(x=>{x.category=category(x);x.observatories=x.observatories||[x.sector].filter(Boolean);});
    const filters=$("reg-type").closest("form");
    function addFilter(id,label,values){const wrap=document.createElement("label");wrap.textContent=label;const select=document.createElement("select");select.id=id;select.append(new Option("Todos",""));wrap.append(select);filters.append(wrap);setOptions(select,values,"Todos");return select;}
    const cat=addFilter("agenda-category","Categoría",categories),obs=addFilter("agenda-observatory","Observatorio",[...new Set(items.flatMap(x=>x.observatories))].sort()),region=addFilter("agenda-region","Región",[...new Set(items.map(x=>x.region||"No informada"))].sort()),org=addFilter("agenda-org","Organizador",distinct(items,"organization")),state=addFilter("agenda-status","Estado",[...new Set(items.map(x=>x.status).filter(Boolean))].sort());
    const include=x=>(!cat.value||x.category===cat.value)&&(!obs.value||x.observatories.includes(obs.value))&&(!region.value||(x.region||"No informada")===region.value)&&(!org.value||x.organization===org.value)&&(!state.value||x.status===state.value);
    setOptions($("reg-type"),distinct(items,"kind"),"Tipo de hito");
    const undated=(sectorDoc.items||[]).filter(x=>!x.date);
    const pending=document.createElement("section");pending.className="section agenda-undated";pending.innerHTML="<h2>Próximos hitos sin fecha confirmada</h2>"+undated.map(x=>'<article><strong>'+escapeHTML(x.title)+'</strong><p>'+escapeHTML(x.organization)+' · '+escapeHTML(x.status)+'</p>'+link(x.url,"Consultar fuente")+'</article>').join("");$("reg-results").after(pending);
    const update=document.createElement("p");update.className="data-note";update.textContent="Última actualización: "+(sectorDoc.generated_at?new Intl.DateTimeFormat("es-CL",{dateStyle:"medium",timeStyle:"short",timeZone:"America/Santiago"}).format(new Date(sectorDoc.generated_at)):"No disponible");const reload=document.createElement("button");reload.type="button";reload.className="quiet-button";reload.textContent="Actualizar agenda";reload.onclick=()=>{const u=new URL(location.href);u.searchParams.set("actualizar",Date.now());location.replace(u.href);};update.append(" ",reload);filters.before(update);
    $("reg-month").value=today().slice(0,7);
    restoreFilters();
    const eventMonth=new URLSearchParams(location.search).get("event-month");if(/^\d{4}-\d{2}$/.test(eventMonth||"")){$("reg-month").value=eventMonth;$("reg-period").value="month";}
    const viewBar=document.createElement("div");viewBar.className="agenda-view-switch";viewBar.innerHTML='<label>Vista <select id="agenda-view"><option value="month">Mensual</option><option value="week">Semanal</option><option value="day">Diaria</option><option value="list">Listado</option></select></label><label>Fecha de referencia <input type="date" id="agenda-day"></label><button class="quiet-button" type="button" id="agenda-prev">Anterior</button><button class="quiet-button" type="button" id="agenda-next">Siguiente</button><a href="agenda-rss/todos.xml">RSS de eventos</a>';filters.after(viewBar);
    const mode=$("agenda-view"),focusDay=$("agenda-day");focusDay.value=today();
    mode.onchange=()=>render();focusDay.onchange=()=>render();
    function moveDay(delta){if(mode.value==="month"){shiftMonth(delta);return;}const d=new Date((focusDay.value||today())+"T12:00:00Z");d.setUTCDate(d.getUTCDate()+delta*(mode.value==="week"?7:1));focusDay.value=d.toISOString().slice(0,10);render();}
    $("agenda-prev").onclick=()=>moveDay(-1);$("agenda-next").onclick=()=>moveDay(1);
    const monthView=document.createElement('section');monthView.className='month-view';monthView.setAttribute('aria-label','Calendario visual mensual');$("reg-results").before(monthView);
    const monthName=m=>new Intl.DateTimeFormat('es-CL',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(m+'-15T12:00:00Z'));
    function shiftMonth(delta){let [y,m]=$("reg-month").value.split('-').map(Number);const d=new Date(Date.UTC(y,m-1+delta,1));$("reg-month").value=d.toISOString().slice(0,7);$("reg-period").value='month';persistFilters();render();}
    function drawMonth(){
      const month=$("reg-month").value||today().slice(0,7),[y,m]=month.split('-').map(Number),offset=(new Date(Date.UTC(y,m-1,1)).getUTCDay()+6)%7,last=new Date(Date.UTC(y,m,0)).getUTCDate(),q=normalize($("reg-query").value),type=$("reg-type").value;
      const monthRows=items.filter(x=>include(x)&&String(x.date||"").slice(0,7)===month&&matches(x,["title","organization","kind","sector","evidence"],q)&&(!type||x.kind===type));
      const byDay=new Map();monthRows.forEach(x=>{const n=Number(String(x.date).slice(8,10));const lastDay=x.end_date&&x.end_date.startsWith(month)?Math.min(last,Number(x.end_date.slice(8,10))):n;for(let k=n;k<=lastDay;k++){if(!byDay.has(k))byDay.set(k,[]);byDay.get(k).push(x)}});
      monthView.innerHTML='<div class="month-toolbar"><button type="button" class="quiet-button month-prev" aria-label="Mes anterior">‹</button><h3>'+escapeHTML(monthName(month))+'</h3><button type="button" class="quiet-button month-next" aria-label="Mes siguiente">›</button><button type="button" class="quiet-button month-today">Hoy</button></div><div class="month-grid">'+['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'].map(x=>'<span class="month-weekday">'+x+'</span>').join('')+'<span class="month-blank"></span>'.repeat(offset)+Array.from({length:last},(_,i)=>{const n=i+1,ds=month+'-'+String(n).padStart(2,'0'),events=byDay.get(n)||[];return '<button type="button" class="month-day'+(ds===today()?' month-current':'')+(events.length?' month-has-events':'')+'" data-day="'+ds+'" aria-label="'+n+' '+(events.length?events.length+' hito'+(events.length===1?'':'s')+' ':'')+dateLabel(ds)+'" '+(!events.length?'disabled':'')+'><strong>'+n+'</strong>'+(events.length?'<small>'+events.length+' hito'+(events.length===1?'':'s')+'</small>':'')+'</button>'}).join('')+'</div><p class="month-note">'+monthRows.length+' hitos registrados en '+escapeHTML(monthName(month))+' · selecciona un día con registros para ver sus detalles. El listado inferior mantiene sus propios filtros de período.</p><div class="month-selection" aria-live="polite"></div>';
      monthView.querySelector('.month-prev').onclick=()=>shiftMonth(-1);monthView.querySelector('.month-next').onclick=()=>shiftMonth(1);monthView.querySelector('.month-today').onclick=()=>{$("reg-month").value=today().slice(0,7);$("reg-period").value='month';persistFilters();render()};
      monthView.querySelectorAll('[data-day]:not(:disabled)').forEach(b=>b.onclick=()=>{monthView.querySelectorAll('[data-day]').forEach(z=>z.removeAttribute('aria-pressed'));b.setAttribute('aria-pressed','true');const ev=byDay.get(Number(b.dataset.day.slice(-2)));monthView.querySelector('.month-selection').innerHTML='<h4>'+escapeHTML(dateLabel(b.dataset.day))+'</h4>'+ev.map(x=>'<article><span class="source-badge">'+escapeHTML(x.category||x.kind||'Hito')+'</span><strong>'+escapeHTML(x.title)+'</strong><small>'+escapeHTML(x.organization||'')+' · '+escapeHTML(basis(x.date_basis))+' · '+escapeHTML(x.status||'')+'</small>'+link(x.url,x.event_category==='sectorial'?'Convocatoria':'Fuente oficial')+icsButton(x)+'</article>').join('')});
    }
    const filtered=()=>{
      const q=normalize($("reg-query").value),period=$("reg-period").value||"7",now=today();
      const base=new Date(now+"T00:00:00Z");
      return items.filter(x=>{
        const date=String(x.date||"").slice(0,10);
        if(!include(x)||!date||!matches(x,["title","organization","kind","sector","evidence","related_instruments"],q))return false;
        if($("reg-type").value&&x.kind!==$("reg-type").value)return false;
        if(period==="history"&&date>=now)return false;
        if(period==="month"&&date.slice(0,7)!==$("reg-month").value)return false;
        if(["7","30","90"].includes(period)){
          const d=new Date(date+"T00:00:00Z"),delta=Math.round((d-base)/86400000);
          if(delta<0||delta>=Number(period))return false;
        }
        return true;
      }).sort((a,b)=>String(a.date).localeCompare(String(b.date))||String(a.title||"").localeCompare(String(b.title||""),"es"));
    };
    function icsButton(x){
      if(!x.date||!["Confirmado","Programado","Plazo legal"].includes(x.status))return "";
      return '<button type="button" class="quiet-button agenda-ics" data-event="'+escapeHTML(x.id||x.date+"|"+x.title)+'">Añadir a calendario (.ics)</button>';
    }
    function downloadEvent(x){
      const enc=v=>String(v||"").replaceAll("\\","\\\\").replace(/\r?\n/g,"\\n").replaceAll(";","\\;").replaceAll(",","\\,");
      const day=x.date.replaceAll("-",""),end=x.end_date||x.date;
      const allDay=!/^\d{2}:\d{2}$/.test(x.start_time||"");
      const stamp=new Date().toISOString().replace(/[-:]/g,"").replace(/\.\d{3}/,"");
      const lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//TechScope Chile//Agenda//ES","CALSCALE:GREGORIAN","BEGIN:VEVENT","UID:"+enc(x.id||day+"-"+x.title)+"@techscope-chile","DTSTAMP:"+stamp,"SUMMARY:"+enc(x.title),"DESCRIPTION:"+enc([x.organization,x.status,x.evidence,x.url].filter(Boolean).join(" | "))];
      if(allDay){const next=new Date(end+"T12:00:00Z");next.setUTCDate(next.getUTCDate()+1);lines.push("DTSTART;VALUE=DATE:"+day,"DTEND;VALUE=DATE:"+next.toISOString().slice(0,10).replaceAll("-",""));}
      else {lines.push("DTSTART;TZID=America/Santiago:"+day+"T"+x.start_time.replace(":","")+"00");if(/^\d{2}:\d{2}$/.test(x.end_time||""))lines.push("DTEND;TZID=America/Santiago:"+end.replaceAll("-","")+"T"+x.end_time.replace(":","")+"00");}
      if(x.venue)lines.push("LOCATION:"+enc(x.venue));if(x.url)lines.push("URL:"+enc(x.url));
      lines.push("END:VEVENT","END:VCALENDAR");
      const a=document.createElement("a"),url=URL.createObjectURL(new Blob([lines.join("\r\n")+"\r\n"],{type:"text/calendar;charset=utf-8"}));a.href=url;a.download="techscope-evento.ics";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    }
    document.addEventListener("click",ev=>{const b=ev.target.closest(".agenda-ics");if(!b)return;const x=items.find(r=>(r.id||r.date+"|"+r.title)===b.dataset.event);if(x)downloadEvent(x);});
    const basis=x=>({candidate:"Fecha pendiente de confirmación",organizer:"Fecha anunciada por organizador",explicit:"Fecha explícita",extracted:"Fecha extraída del aviso",calculated:"Fecha calculada",publication:"Publicación",effective:"Entrada en vigencia"}[x]||x||"Fecha identificada");
    const render=()=>{
      monthView.hidden=mode.value!=="month";if(mode.value==="month")drawMonth();
      let rows=filtered();
      if(mode.value==="week"||mode.value==="day"){
        const from=focusDay.value||today();const d=new Date(from+"T12:00:00Z");d.setUTCDate(d.getUTCDate()+(mode.value==="week"?7:1));const to=d.toISOString().slice(0,10);
        const q=normalize($("reg-query").value),type=$("reg-type").value;
        rows=items.filter(x=>include(x)&&(!type||x.kind===type)&&matches(x,["title","organization","kind","sector","evidence"],q)&&x.date<to&&(x.end_date||x.date)>=from).sort((a,b)=>a.date.localeCompare(b.date)||String(a.start_time||"99").localeCompare(String(b.start_time||"99")));
      }
      $("reg-meta").textContent=rows.length+" hitos en el período · "+items.length+" fechas registradas";
      const groups=new Map();for(const row of rows){const key=String(row.date).slice(0,mode.value==="week"||mode.value==="day"?10:7);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(row);}
      $("reg-results").innerHTML=rows.length?[...groups.entries()].map(([month,events])=>'<section class="calendar-month"><h3>'+escapeHTML(month.length===10?dateLabel(month):new Intl.DateTimeFormat("es-CL",{month:"long",year:"numeric",timeZone:"America/Santiago"}).format(new Date(month+"-15T12:00:00Z")))+'</h3>'+events.map(x=>'<article class="calendar-event"><time datetime="'+escapeHTML(x.date)+'">'+dateLabel(x.date)+'</time><div><span class="source-badge">'+escapeHTML(x.category||x.kind||"Hito")+' · '+escapeHTML(basis(x.date_basis))+'</span><h4>'+escapeHTML(x.title||"Hito regulatorio")+'</h4><p>'+escapeHTML([x.organization||"Organismo no informado",x.sector||"Regulación digital",x.start_time?x.start_time+" h":null,x.venue].filter(Boolean).join(" · "))+'</p><p>'+escapeHTML(x.evidence||"Fecha identificada en la fuente.")+'</p>'+(x.related_instruments?.length?'<small>Relacionado: '+escapeHTML(x.related_instruments.join(" · "))+'</small>':'')+'</div><div>'+link(x.url,"Fuente")+icsButton(x)+'<small>'+escapeHTML(x.status||"Estado por verificar")+'</small></div></article>').join("")+'</section>').join(""):'<p class="empty-state">No hay fechas para este período y filtros. Revisa el historial o consulta el calendario ICS.</p>';
    };
    wire(["reg-query","reg-period","reg-month","reg-type"],render);[cat,obs,region,org,state].forEach(x=>x.addEventListener("change",()=>{persistFilters();render();}));
    $("reg-export").onclick=()=>downloadCSV("techscope-calendario-regulatorio.csv",["fecha","hito","tipo","organismo","sector","base_fecha","estado","instrumentos_relacionados","fuente"],filtered().map(x=>[x.date,x.title,x.kind,x.organization,x.sector,basis(x.date_basis),x.status,(x.related_instruments||[]).join(" | "),x.url]));
    render();
  }
  const start=async()=>{
    try{
      if(view==="biblioteca")await library();
      else if(view==="obligaciones")await obligations();
      else if(view==="oiv")await oiv();
      else if(view==="calendario")await calendar();
    }catch(error){
      const meta=$("reg-meta");if(meta)meta.textContent="No fue posible cargar los datos: "+error.message;
      const results=$("reg-results");if(results)results.innerHTML='<p class="empty-state">Los archivos de datos no están disponibles en este corte. <a href="fuentes/">Consulta fuentes y cobertura</a>.</p>';
    }
  };
  start();
})();