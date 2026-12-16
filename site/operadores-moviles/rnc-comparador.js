"use strict";
function parseCSV(s){let rows=[],r=[],v="",q=false;for(let i=0;i<s.length;i++){let c=s[i];if(q){if(c==='"'&&s[i+1]==='"'){v+='"';i++}else if(c==='"')q=false;else v+=c}else if(c==='"')q=true;else if(c===','){r.push(v);v=""}else if(c==='\n'){r.push(v.replace(/\r$/,""));rows.push(r);r=[];v=""}else v+=c}if(v||r.length){r.push(v.replace(/\r$/,""));rows.push(r)}const header=rows.shift();header[0]=header[0].replace(/^\uFEFF/,"");return rows.filter(x=>x.length===header.length).map(row=>Object.fromEntries(header.map((k,i)=>[k,row[i]])))}
function aggregate(rows,codes){const groups=new Map();for(const r of rows){if(!codes.has(r.codigo_comuna))continue;const op=r.operador.toUpperCase();if(!groups.has(op))groups.set(op,{op,n:0,valid:0,positive:0,area:0,covered:0});const g=groups.get(op);g.n++;if(r.superficie_comunal_km2===""||r.cobertura_territorial_pct==="")continue;const a=Number(r.superficie_comunal_km2),p=Number(r.cobertura_territorial_pct);if(!Number.isFinite(a)||a<=0||!Number.isFinite(p)||p<0||p>100)continue;g.valid++;g.positive+=p>0?1:0;g.area+=a;g.covered+=a*p/100}return [...groups.values()].map(g=>({...g,pct:g.area?100*g.covered/g.area:null})).sort((a,b)=>(b.pct??-1)-(a.pct??-1))}

(async()=>{
const $=id=>document.getElementById(id), root="../conectividad/data/rnc/";
const paths=["cobertura_5g_geometria_original.csv","cobertura_territorial_2025_06.csv","cobertura_claro_4g_original.csv","research-warehouse/cobertura_territorial_original_long.csv","piloto_poblacional_5g.csv","universo_comunal.csv","research-warehouse/estaciones_long_2024_2025.csv"];
const safe=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=(v,d=2)=>v===null?"Sin datos":Number(v).toLocaleString("es-CL",{minimumFractionDigits:d,maximumFractionDigits:d});
const tab=(headers,rows)=>'<table><thead><tr>'+headers.map(x=>'<th scope="col">'+safe(x)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((x,i)=>i===0?'<th scope="row">'+safe(x)+'</th>':'<td data-label="'+safe(headers[i])+'">'+safe(x)+'</td>').join("")+'</tr>').join("")+'</tbody></table>';
const op=["CLARO","ENTEL","MOVISTAR","WOM"];let exportRows=[],exportHeader=[];
try{
const [original,simple,claro,hist,pilot,universe,stations]=await Promise.all(paths.map(async p=>{const r=await fetch(root+p);if(!r.ok)throw Error(p+" HTTP "+r.status);return parseCSV(await r.text())}));
if(original.length!==1384||universe.length!==346||simple.length!==2768||claro.length!==346||hist.length!==3806||pilot.length!==96||stations.length!==8881)throw Error("Cambió el universo versionado; requiere revisión metodológica.");
const region=$("op-region"),commune=$("op-commune"),mode=$("op-mode"),tech=$("op-tech"),history=$("op-history"),download=$("op-download");
const add=(select,value,label)=>{const o=document.createElement("option");o.value=value;o.textContent=label;select.append(o)};
[...new Set(universe.map(x=>x.region))].sort((a,b)=>a.localeCompare(b,"es")).forEach(r=>add(region,r,r));
function updateCommunes(){commune.replaceChildren();add(commune,"","Todas las comunas");universe.filter(r=>!region.value||r.region===region.value).sort((a,b)=>a.comuna.localeCompare(b.comuna,"es")).forEach(r=>add(commune,r.codigo_comuna,r.comuna));}
const key=r=>[r.periodo_nominal,r.operador.toUpperCase(),r.tecnologia].join("|");const keys=[...new Set(hist.map(key))].sort().reverse();keys.forEach(k=>add(history,k,k.split("|").join(" · ")));history.disabled=false;
const selected=()=>new Set(universe.filter(r=>(!region.value||r.region===region.value)&&(!commune.value||r.codigo_comuna===commune.value)).map(r=>r.codigo_comuna));
const label=()=>commune.value?universe.find(r=>r.codigo_comuna===commune.value).comuna:region.value||"Chile";
const areaHeader=["Operador","Superficie cubierta (km²)","Superficie cubierta (%)","Comunas positivas","Comunas válidas","Universo de comunas","Denominador (km²)"];
function areaTable(data,codes){return aggregate(data,codes).map(g=>[g.op,g.valid?fmt(g.covered):"Sin datos",g.valid?fmt(g.pct):"Sin datos",g.valid?g.positive:"Sin datos",g.valid,codes.size,g.valid?fmt(g.area):"Sin datos"])}
function render(){const codes=selected(),m=mode.value;let heads=[],rows=[],note="";
$("op-tech-label").hidden=m!=="station";
if(m==="original"||m==="simple"||m==="claro"){const data=m==="original"?original:m==="simple"?simple.filter(x=>x.tecnologia==="4G"):claro;heads=areaHeader;rows=areaTable(data,codes);if(m==="simple"){rows.sort((a,b)=>String(a[0]).localeCompare(String(b[0])));note="Exploratorio · geometrías simplificadas a 0,001 grados; sensibilidad material a la simplificación. Orden alfabético, no ranking definitivo."}else if(m==="claro"){note="Solo Claro tiene geometría original 4G recuperada. Sin comparación entre operadores."}else note="5G original · junio 2025 nominal. Orden por proporción de superficie analizada; alcance de las capas no acreditado."}
else if(m==="pilot"){heads=["Operador","Población tabulada","% población tabulada (estimación por área)","% viviendas particulares tabuladas (estimación por área)"];note="Piloto no representativo de 24 comunas; sin extrapolación regional o nacional.";if(commune.value)rows=pilot.filter(r=>codes.has(r.codigo_comuna)).sort((a,b)=>a.operador.localeCompare(b.operador)).map(r=>[r.operador.toUpperCase(),r.poblacion_tabulada,fmt(Number(r.area_pop_pct)),fmt(Number(r.area_viv_pct))]);if(!rows.length)note+=" Selecciona una comuna con piloto disponible; sin datos para esta selección."}
else {heads=["Operador","Registros CRM (julio 2025)"];const by=new Map();for(const r of stations){if(r.periodo!=="2025-07"||r.tecnologia!==tech.value||!codes.has(r.codigo_comuna))continue;let k=r.empresa_original.toUpperCase();by.set(k,(by.get(k)||0)+Number(r.registros))}rows=op.map(k=>[k,by.has(k)?by.get(k):"Sin registros en la selección"]);note="Inventario CRM · "+tech.value+" · julio 2025. Registros, no sitios físicos únicos ni estaciones activas verificadas. La ausencia de registros no acredita ausencia de infraestructura."}
$("op-status").textContent=label()+" · "+codes.size+" comuna(s). "+note;
$("op-results").innerHTML=rows.length?tab(heads,rows):"<p>Sin datos para esta selección.</p>";
exportHeader=["Territorio","Modo","Tecnología CRM",...heads];exportRows=rows.map(r=>[label(),m,m==="station"?tech.value:"",...r]);download.disabled=!rows.length;
renderHistory();
}
function renderHistory(){if(!history.value){$("op-hresults").innerHTML="";$("op-hstatus").textContent="Selecciona una capa para consultar su agregado territorial.";return}const rows=areaTable(hist.filter(r=>key(r)===history.value),selected());$("op-hstatus").textContent=label()+" · "+history.value.split("|").join(" · ")+" · capa no homologada."; $("op-hresults").innerHTML=rows.length?tab(areaHeader,rows):"<p>Sin datos para esta selección.</p>"}
region.addEventListener("change",()=>{updateCommunes();render()});[commune,mode,tech].forEach(e=>e.addEventListener("change",render));history.addEventListener("change",renderHistory);
download.addEventListener("click",()=>{const quote=x=>'"'+String(x).replace(/"/g,'""')+'"';const csv=[exportHeader,...exportRows].map(r=>r.map(quote).join(";")).join("\n");const url=URL.createObjectURL(new Blob(["\uFEFF"+csv],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="techscope-rnc-seleccion.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
updateCommunes();render();
}catch(e){$("op-status").textContent="No fue posible cargar las matrices: "+e.message+". Consulta las descargas originales y el cuadro nacional estático.";}
})();
