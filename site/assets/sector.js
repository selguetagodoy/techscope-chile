(()=>{
  const q=document.querySelector('#sector-query'),type=document.querySelector('#sector-type'),root=document.querySelector('#sector-records'),count=document.querySelector('#sector-count');
  if(!q||!type||!root||!count)return;
  const norm=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const size=18;let page=1,loading=null,loaded=false;
  const pager=document.createElement('div');pager.className='sector-pager';root.after(pager);
  const archive=root.dataset.archiveUrl;
  const notice=document.createElement('p');notice.className='data-note';notice.setAttribute('role','status');pager.after(notice);
  const labels={norma:'Norma',proyecto:'Proyecto',consulta:'Consulta',noticia:'Noticia',votacion:'Votación',indicacion:'Indicación',informe_legislativo:'Informe legislativo',alerta:'Alerta técnica'};
  const currentRows=()=>[...root.querySelectorAll('[data-record]')];
  const matches=()=>currentRows().filter(r=>norm(r.textContent).includes(norm(q.value))&&(!type.value||r.dataset.type===type.value)&&(!root.dataset.dateFrom||(r.dataset.date||'')>=root.dataset.dateFrom)&&(!root.dataset.dateTo||(r.dataset.date||'')&&(r.dataset.date||'')<=root.dataset.dateTo));
  function filter(){
    const matched=matches(),pages=Math.max(1,Math.ceil(matched.length/size));page=Math.min(page,pages);
    const visible=new Set(matched.slice((page-1)*size,page*size));
    for(const r of currentRows())r.hidden=!visible.has(r);
    count.textContent=matched.length+' documentos'+(archive&&!loaded?' (vista reciente)':'');
    pager.replaceChildren();pager.hidden=false;
    if(!matched.length){pager.textContent='No hay documentos que coincidan con estos filtros.';return;}
    const label=document.createElement('span');label.textContent='Página '+page+' de '+pages+' · '+matched.length+' documentos';
    for(const [title,step] of [['Anterior',-1],['Siguiente',1]]){const b=document.createElement('button');b.type='button';b.className='quiet-button';b.textContent=title;b.disabled=page+step<1||page+step>pages;b.onclick=()=>{page+=step;filter();root.scrollIntoView({block:'start'})};pager.append(b);}
    pager.insertBefore(label,pager.lastChild);pager.hidden=pages<=1;
  }
  function makeRow(r){
    const a=document.createElement('article');a.className='sector-record';a.dataset.record='';a.dataset.type=r.type||'';a.dataset.date=r.date||'';
    const badge=document.createElement('span');badge.className='ts-type';badge.textContent=labels[r.type]||'Documento';
    const meta=document.createElement('div');meta.className='data-note';meta.textContent=[r.date_label,r.organization].filter(Boolean).join(' · ');
    const h=document.createElement('h3'),link=document.createElement('a');link.href='../registro/'+encodeURIComponent(r.slug)+'/';link.textContent=r.title;h.append(link);
    a.append(badge,meta,h);
    if(r.official_title&&r.official_title!==r.title){const small=document.createElement('small');small.className='official-title';small.textContent='Título oficial: '+r.official_title;a.append(small);}
    const p=document.createElement('p');p.textContent=r.summary||'';a.append(p);
    const src=document.createElement('a');try{const u=new URL(r.url);if(['http:','https:'].includes(u.protocol))src.href=u.href;}catch{}src.textContent='Fuente original ↗';a.append(src);return a;
  }
  async function ensureArchive(){
    if(!archive||loaded)return true;if(loading)return loading;
    notice.textContent='Cargando archivo sectorial completo…';
    loading=(async()=>{try{
      const response=await fetch(archive,{cache:'no-cache'});if(!response.ok)throw Error('HTTP '+response.status);
      const data=await response.json();if(!Array.isArray(data.items)||data.items.length!==data.count||data.items.some(r=>!r.slug||!r.title))throw Error('Archivo incompleto');
      const selected=type.value;const options=new Set([...type.options].map(o=>o.value));
      for(const key of new Set(data.items.map(r=>r.type).filter(Boolean))){if(!options.has(key)){const option=new Option(labels[key]||key,key);type.append(option);}}
      type.value=selected;root.replaceChildren(...data.items.map(makeRow));loaded=true;notice.textContent='Archivo sectorial completo · '+data.count+' documentos.';button.hidden=true;return true;
    }catch{notice.textContent='No fue posible cargar el archivo completo. Se mantiene la vista reciente; vuelve a intentar.';return false;}finally{loading=null;filter();}})();
    return loading;
  }
  const button=document.createElement('button');button.type='button';button.className='quiet-button';button.textContent='Cargar archivo sectorial completo';button.hidden=!archive;notice.after(button);button.onclick=async()=>{await ensureArchive();filter();};
  async function changed(){page=1;filter();await ensureArchive();filter();}
  q.addEventListener('input',changed);type.addEventListener('change',changed);
  filter();
  const csv=v=>{let s=String(v??'');if(/^[=+\-@]/.test(s.trimStart()))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
  document.querySelector('#sector-export').onclick=async()=>{
    if(!await ensureArchive())return;
    const result=[['Título','Fecha','Tipo','Fuente'],...matches().map(r=>[r.querySelector('h3').textContent,r.dataset.date,r.dataset.type,r.lastElementChild.href])].map(r=>r.map(csv).join(',')).join('\r\n');
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',result],{type:'text/csv;charset=utf-8'}));a.download='techscope-sector.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
})();
