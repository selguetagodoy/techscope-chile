from .common import get_url, FetchError
import json
def fetch(source,state,now,previous=None):
    url=source["url"].rstrip("/")+"/query"
    body,_=get_url(url,state,source["id"]+":dpa2020",params={"where":"1=1","outFields":"cut_reg,cut_prov,cut_com,region,provincia,comuna","returnGeometry":"true","outSR":4326,"maxAllowableOffset":0.005,"f":"geojson"},timeout=(10,90))
    if body is None:return None
    obj=json.loads(body)
    fs=obj.get("features",[])
    if len(fs)<300 or obj.get("error"):raise FetchError("Cobertura cartográfica incompleta")
    for f in fs:
        if not f.get("geometry") or not f.get("properties",{}).get("cut_com"):raise FetchError("Geometría sin código comunal")
    return {"type":"FeatureCollection","features":fs,"metadata":{"source_id":source["id"],"source_url":source["url"],"captured_at":now.isoformat(),"reference_year":2020,"attribution":"DPA 2020 · IDE Chile / SUBDERE, servicio MINVU. Límites referenciales."}}
