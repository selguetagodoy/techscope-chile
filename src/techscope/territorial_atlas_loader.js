/* Deferred Atlas bootstrap. No data or heavy scripts until activation. */
(function installAtlasLoader(doc,location) {
  "use strict";
  const button=doc.getElementById("atlas-open"), status=doc.getElementById("ta-mode");
  const src=doc.currentScript?.dataset.atlasSrc;
  if(!button||!status||!src)return;
  let ready=doc.readyState==="complete", requested=false, loading=false;
  const deep=new URLSearchParams(location.search).has("atlas_metric");
  function request(){
    requested=true;
    if(!ready||loading)return;
    loading=true;
    button.disabled=true;
    status.textContent="Cargando atlas territorial…";
    const script=doc.createElement("script");
    script.src=src;
    const fail=()=>{
      script.remove();
      loading=false;
      requested=false;
      button.disabled=false;
      status.textContent="No se pudo cargar el atlas. Reintentar.";
    };
    script.onerror=fail;
    script.onload=()=>{
      if(typeof button.onclick!=="function"){fail();return;}
      button.removeEventListener("click",request);
      button.disabled=false;
      status.textContent="";
      button.click();
    };
    doc.head.append(script);
  }
  button.addEventListener("click",request);
  if(deep)requested=true;
  if(ready){if(requested)request();}
  else doc.addEventListener("DOMContentLoaded",()=>{ready=true;if(requested)request();},{once:true});
})(document,window.location);
