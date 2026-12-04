"""Optimize the upstream dashboard without changing statistical or geographic inputs."""
def optimize_dashboard(js):
    def replace(old,new):
        nonlocal js
        if js.count(old)!=1:
            raise RuntimeError("Dark Signal dashboard anchor changed: "+old[:90])
        js=js.replace(old,new,1)
    replace("let geoLayer;","let geoLayer, activeMapScale, geoPromise;")
    replace("L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {","const baseTiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {")
    replace("}).addTo(map);\n\nlet master", "});\n\nlet master")
    replace("function renderMap(geojson) {\n  const scale = makeScale();\n  if (geoLayer) geoLayer.remove();","""function renderMap(geojson) {
  if (!geojson) return;
  const scale = activeMapScale = makeScale();
  if (geoLayer) {
    geoLayer.options.style = f => featureStyle(f, activeMapScale);
    geoLayer.setStyle(geoLayer.options.style);
    updateLegend(scale);
    return;
  }""")
    replace("style: f => featureStyle(f, scale),","style: f => featureStyle(f, activeMapScale),")
    replace("geoLayer.setStyle(f => featureStyle(f, scale));\n      });","geoLayer.setStyle(f => featureStyle(f, activeMapScale));\n      });")
    replace("document.getElementById('map-scale').addEventListener('change',()=>renderMap(window.__geojson));renderMap(window.__geojson);","document.getElementById('map-scale').addEventListener('change',()=>{if(window.__geojson)renderMap(window.__geojson);else ensureGeo().catch(()=>{});});")
    replace("b.addEventListener('click',()=>{map.fitBounds(bounds,{maxZoom,padding:[12,12]});","b.addEventListener('click',()=>{ensureGeo().catch(()=>{});map.fitBounds(bounds,{maxZoom,padding:[12,12]});")
    replace("region.addEventListener('change',()=>{","region.addEventListener('change',async()=>{\n    try { await ensureGeo(); } catch { return; }")
    replace("  if (geoLayer) {\n    geoLayer.eachLayer(layer => {","  if (!geoLayer) { ensureGeo().then(()=>{if(selectedCommuneCode===code)focusCommune(code)}).catch(()=>{});return; }\n  if (geoLayer) {\n    geoLayer.eachLayer(layer => {")
    replace("async function init() {","""function ensureGeo(){
  if (geoPromise) return geoPromise;
  const status=document.getElementById('ds-map-status');
  if(status)status.textContent='Cargando geometría comunal...';
  geoPromise=loadGeo().then(g=>{
    window.__geojson=g;
    if(!map.hasLayer(baseTiles))baseTiles.addTo(map);
    map.invalidateSize();
    renderMap(g);
    if(status)status.remove();
    return g;
  }).catch(err=>{
    geoPromise=null;
    if(status){status.textContent='No se pudo cargar el mapa. ';const retry=document.createElement('button');retry.type='button';retry.textContent='Reintentar';retry.onclick=()=>ensureGeo().catch(()=>{});status.append(retry);}
    throw err;
  });
  return geoPromise;
}
function deferGeo(){
  const target=document.getElementById('map');
  const status=document.createElement('p');status.id='ds-map-status';status.setAttribute('role','status');status.textContent='El mapa carga al acercarse a esta sección. ';
  const button=document.createElement('button');button.type='button';button.textContent='Cargar mapa';button.onclick=()=>ensureGeo().catch(()=>{});status.append(button);target.before(status);
  if(!('IntersectionObserver' in window)){ensureGeo().catch(()=>{});return;}
  const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){observer.disconnect();ensureGeo().catch(()=>{});}},{rootMargin:'250px'});
  observer.observe(target);
}
async function init() {""")
    replace("const [rows, geojson, sectorRows, ageRows, financialRows] = await Promise.all([loadMaster(), loadGeo(), loadSector(), loadAgeUse(), loadFinancials()]);","const [rows, sectorRows, ageRows, financialRows] = await Promise.all([loadMaster(), loadSector(), loadAgeUse(), loadFinancials()]);")
    replace("    window.__geojson = geojson;\n","")
    replace("    renderMap(geojson);\n    setupMapViews();","    setupMapViews();\n    deferGeo();")
    return js
