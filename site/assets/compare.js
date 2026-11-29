(()=>{'use strict';
const el=id=>document.getElementById(id),a=el('a'),b=el('b'),mode=el('mode'),notice=el('notice'),chart=el('compare-chart'),body=el('compare-table'),exp=el('export');
const fmt=new Intl.NumberFormat('es-CL',{maximumFractionDigits:2});let series=[],output=[];
const svgNS='http://www.w3.org/2000/svg';
function svgNode(tag,attrs={},label){const n=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(label!=null)n.textContent=label;return n;}
function addOption(select,s){const o=document.createElement('option');o.value=s.id;o.textContent=s.title+' · '+s.frequency;select.append(o);}
function clear(msg){notice.textContent=msg;chart.replaceChildren();body.replaceChildren();el('source-links').replaceChildren();output=[];exp.disabled=true;}
function reconcile(){const x=series.find(s=>s.id===a.value),old=b.value;b.replaceChildren();if(!x)return;series.filter(y=>y.id!==x.id&&y.frequency===x.frequency).forEach(y=>addOption(b,y));if([...b.options].some(o=>o.value===old))b.value=old;render();}
function render(){
 const x=series.find(s=>s.id===a.value),y=series.find(s=>s.id===b.value);if(!x||!y){clear('No hay una segunda serie de frecuencia compatible.');return;}
 mode.options[1].disabled=x.unit!==y.unit;if(mode.value==='raw'&&mode.options[1].disabled)mode.value='index';
 const ym=new Map(y.observations.filter(o=>Number.isFinite(o.value)).map(o=>[o.period,o.value]));
 let rows=x.observations.filter(o=>Number.isFinite(o.value)&&ym.has(o.period)).map(o=>({period:o.period,a:o.value,b:ym.get(o.period)})).sort((p,q)=>p.period.localeCompare(q.period));
 if(mode.value==='index'){const start=rows.findIndex(r=>r.a>0&&r.b>0);if(start<0){clear('No hay período común con valores positivos.');return;}rows=rows.slice(start);const first=rows[0];rows=rows.map(r=>({...r,a:r.a/first.a*100,b:r.b/first.b*100}));}
 if(!rows.length){clear('Las series no tienen observaciones coincidentes.');return;}
 output=rows;exp.disabled=false;const label=mode.value==='raw'?x.unit:'Índice base 100';
 notice.textContent=rows.length+' períodos comunes · '+rows[0].period+' a '+rows.at(-1).period+' · '+label;
 el('label-a').textContent=x.title;el('label-b').textContent=y.title;
 body.replaceChildren(...rows.map(r=>{const tr=document.createElement('tr');for(const val of [r.period,fmt.format(r.a),fmt.format(r.b)]){const td=document.createElement('td');td.textContent=val;tr.append(td);}return tr;}));
 const links=el('source-links');links.replaceChildren();[x,y].forEach((s,i)=>{if(i)links.append(' · ');const anchor=document.createElement('a');anchor.href=s.source_url;anchor.textContent=s.title+' — fuente';links.append(anchor);});
 const W=720,H=300,L=78,R=20,T=20,B=48,values=rows.flatMap(r=>[r.a,r.b]),min=Math.min(...values),max=Math.max(...values),span=max-min||1;
 const pos=(i,v)=>[L+(W-L-R)*i/Math.max(1,rows.length-1),H-B-(H-T-B)*(v-min)/span];
 const svg=svgNode('svg',{viewBox:'0 0 '+W+' '+H,role:'img','aria-label':'Comparación de '+x.title+' y '+y.title,style:'width:100%;height:auto;max-height:440px'});
 for(let j=0;j<5;j++){const v=min+span*j/4,py=pos(0,v)[1];svg.append(svgNode('line',{x1:L,x2:W-R,y1:py,y2:py,stroke:'#cbd5e1','stroke-dasharray':'3 4'}),svgNode('text',{x:L-7,y:py+4,'text-anchor':'end','font-size':11,fill:'#475569'},fmt.format(v)));}
 for(const [k,color] of [['a','#0B2545'],['b','#047857']]){svg.append(svgNode('polyline',{points:rows.map((r,i)=>pos(i,r[k]).join(',')).join(' '),fill:'none',stroke:color,'stroke-width':2.5,'stroke-linejoin':'round'}));if(rows.length===1){const [cx,cy]=pos(0,rows[0][k]);svg.append(svgNode('circle',{cx,cy,r:4,fill:color}));}}
 for(const i of [...new Set([0,Math.floor((rows.length-1)/2),rows.length-1])])svg.append(svgNode('text',{x:pos(i,min)[0],y:H-B+18,'text-anchor':i===0?'start':i===rows.length-1?'end':'middle','font-size':11,fill:'#475569'},rows[i].period));
 const legend=document.createElement('p');legend.style.fontSize='13px';for(const [s,c] of [[x,'#0B2545'],[y,'#047857']]){const span=document.createElement('span');span.style.color=c;span.style.marginRight='16px';span.textContent='━ '+s.title;legend.append(span);}
 chart.replaceChildren(legend,svg);
}
function csv(v){return '"'+String(v).replaceAll('"','""')+'"';}
exp.addEventListener('click',()=>{if(!output.length)return;const x=series.find(s=>s.id===a.value),y=series.find(s=>s.id===b.value);const csvText=[['periodo',x.id,y.id,'escala'],...output.map(r=>[r.period,r.a,r.b,mode.value])].map(r=>r.map(csv).join(',')).join('\r\n');const url=URL.createObjectURL(new Blob(['\uFEFF'+csvText],{type:'text/csv;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download='techscope-comparacion.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
a.addEventListener('change',reconcile);b.addEventListener('change',render);mode.addEventListener('change',render);
fetch('../data/statistics.json').then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json();}).then(d=>{series=d.indicators.filter(s=>s.observations?.length&&s.frequency);series.forEach(s=>addOption(a,s));a.value=series.some(s=>s.id==='subtel-traffic-fixed')?'subtel-traffic-fixed':series[0]?.id;reconcile();if([...b.options].some(o=>o.value==='subtel-traffic-mobile')){b.value='subtel-traffic-mobile';render();}}).catch(()=>clear('No se pudieron cargar las series. Reintenta más tarde.'));
})();