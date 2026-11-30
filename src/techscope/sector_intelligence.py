"""Small, auditable sector data export for the specialized public panels."""
from .storage import DATA, SITE, read_json, atomic_json
from .editorial import normalized, editorial_eligible, ranked_editorial, publication_time

KEYS = {"inteligencia-empresarial","data-centers","telecomunicaciones","economia-digital","ia-datos","ciberseguridad"}
FIELDS = ("project_id","title","owner","region","commune","status","date","investment_usd","electrical_capacity_mw","water_volume_m3","water_source","url")
SECTOR_TERMS = ("centro de datos","servicios globales","data center","telecomunic","tecnolog","digital","inteligencia artificial","fintech")
BUSINESS_TERMS = ("adquisici","fusion","inversi","asociaci","alianza","concentracion","financiamiento","expansion","capital","levantar","instala","inaugur","nuevos socios","amplia su red","centenar de socios","pone en marcha")
def business_record(record):
    title=normalized(record.get("title") or "")
    if record.get("record_type") not in {"noticia","norma","dictamen"}:
        return False
    if any(x in title for x in ("imitaciones digitales","proyecto de ley","oficio relativo","votacion general")):
        return False
    return editorial_eligible(record) and any(x in title for x in SECTOR_TERMS) and (any(x in title for x in BUSINESS_TERMS) or (record.get("source_id")=="investchile-blog" and any(x in title for x in ("pone en marcha","inaugur","instal","lanzamiento"))))

def paired_share(indicators, numerator_id, denominator_id, title):
    """Pair the same reported period, never combine different vintages."""
    from math import isfinite
    n,d=(indicators.get(k,{}) for k in (numerator_id,denominator_id))
    def values(series):
        return {str(x["period"]):x["value"] for x in series.get("observations",[]) if x.get("period") and isinstance(x.get("value"),(int,float)) and not isinstance(x["value"],bool) and isfinite(x["value"])}
    a,b=values(n),values(d)
    observations=[{"period":p,"value":round(100*a[p]/b[p],4)} for p in sorted(a.keys() & b.keys()) if b[p]>0 and 0<=a[p]<=b[p]]
    return {"title":title,"unit":"%","source_url":n.get("source_url"),"denominator_source_url":d.get("source_url"),"observations":observations,"note":"Cálculo sobre el mismo mes y universo informado. Conexiones, no personas."}

def sector_indicators(stats):
    from math import isfinite
    indicators={i["id"]:i for i in (stats or {}).get("indicators",[]) if i.get("id")}
    def extract(key):
        i=indicators.get(key,{})
        if not i:return {}
        rows=[{"period":str(x["period"]),"value":x["value"]} for x in i.get("observations",[]) if x.get("period") and isinstance(x.get("value"),(int,float)) and not isinstance(x["value"],bool) and isfinite(x["value"])]
        rows.sort(key=lambda x:x["period"])
        return {**{k:i.get(k) for k in ("id","title","unit","source_url","source","frequency","note")},"observations":rows}
    return {
        "fiber_share":paired_share(indicators,"subtel-fiber","subtel-fixed-internet","Fibra en conexiones fijas"),
        "fiveg_share":paired_share(indicators,"subtel-5g-connections","subtel-mobile-internet","5G en conexiones móviles"),
        "fixed":extract("subtel-fixed-internet"),"mobile":extract("subtel-mobile-internet"),
        "fixed_traffic":extract("subtel-traffic-fixed"),"mobile_traffic":extract("subtel-traffic-mobile"),
        "ict_exports":extract("BX.GSR.CCIS.CD"),"ict_share":extract("BX.GSR.CCIS.ZS"),
        "domains":extract("nic-cl-domains-stock"),"claveunica":extract("sgd-2da9b023-cantidad"),
        "pisee":extract("sgd-6c084e76-cantidad_total") or extract("sgd-6c084e76-total"),
    }

def datacenter_geography(items, features):
    """Join official municipality boundaries; no facility coordinates are inferred."""
    by_name={normalized(x.get("properties",{}).get("comuna")):x for x in features}
    groups={}
    for row in items:
        name=normalized(row.get("commune") or "")
        matches=[name] if name in by_name else [x.strip() for x in name.split("-") if x.strip() in by_name]
        for name in set(matches):
            groups.setdefault(name,[]).append(str(row["project_id"]))
    out=[]
    for name,ids in sorted(groups.items()):
        feature=by_name[name]
        p=feature.get("properties",{})
        out.append({"type":"Feature","properties":{"name":p.get("comuna"),"region":p.get("region"),"code":p.get("cut_com"),"project_ids":sorted(set(ids))},"geometry":feature.get("geometry")})
    return {"type":"FeatureCollection","features":out,"method":"Límites comunales MOP/DPA; coincidencia por nombre, no ubicación puntual."}

def documentary_series(records, predicate, now, months=12):
    """Monthly indexed publications, not an estimate of underlying real-world events."""
    from collections import Counter
    from zoneinfo import ZoneInfo
    local=now.astimezone(ZoneInfo("America/Santiago"))
    keys=[]
    for offset in reversed(range(months)):
        year,month=divmod(local.year*12+local.month-1-offset,12)
        keys.append(f"{year:04d}-{month+1:02d}")
    rows=ranked_editorial([r for r in records if predicate(r) and publication_time(r) and publication_time(r)<=now],now)
    counts=Counter(publication_time(r).astimezone(ZoneInfo("America/Santiago")).strftime("%Y-%m") for r in rows)
    return [{"period":k,"value":counts[k]} for k in keys if counts[k]>0]


def documentary_indicators(records, now):
    def cyber(r):
        return r.get("source_id")=="csirt-alerts" and r.get("record_type")=="alerta" and editorial_eligible(r)
    def ai(r):
        subject=normalized(r.get("title"))
        return editorial_eligible(r) and r.get("record_type") in {"norma","proyecto","votacion","indicacion","informe_legislativo","consulta"} and any(t in subject for t in ("inteligencia artificial","datos personales","proteccion de datos","imitaciones digitales"))
    return {"cyber_alerts":documentary_series(records,cyber,now),
            "ai_regulation":documentary_series(records,ai,now),
            "business":documentary_series(records,business_record,now)}


def build_snapshot(records,stats=None):
    curated=read_json(DATA/"curated/sector_intelligence.json",{})
    seia=read_json(DATA/"datasets/sea-e-seia-datacenters.json",{})
    items={str(r["project_id"]):r for r in seia.get("items",[]) if r.get("project_id")}
    pub=read_json(DATA/"curated/public_signals.json",{})
    framework=read_json(DATA/"curated/regulatory_framework.json",[])
    commerce=next((x for x in read_json(DATA/"datasets/bcch-online.json",{}).get("indicators",[]) if x.get("id")=="bcch-online-share"),{})
    from datetime import datetime, timezone
    recent=ranked_editorial([r for r in records if business_record(r)],datetime.now(timezone.utc))[:30]
    result={**curated,"seia":{"captured_at":seia.get("captured_at"),"source_url":seia.get("source_url"),"items":[{k:r.get(k) for k in FIELDS} for r in items.values()]},"telecom":read_json(DATA/"curated/telecom_dashboard.json",{}),"commerce":commerce,"associations":[x for x in pub.get("accounts",[]) if x.get("kind")=="Gremial"],"obligations":read_json(DATA/"curated/cyber_obligations.json",{}).get("items",[]),"ai_framework":[x for x in framework if x.get("sector")=="ia-datos"],"business_records":[{k:r.get(k) for k in ("title","url","published_at","organization","record_type","editorial_status")} for r in recent]}
    result["market_indicators"]=sector_indicators(stats)
    result["documentary_indicators"]=documentary_indicators(records,datetime.now(timezone.utc))
    employment=read_json(DATA/"datasets/ine-employment-ict.json",{})
    result["employment_series"]=employment
    values=employment.get("observations",[])
    if values:
        latest=values[-1]
        result["employment"]={**result.get("employment",{}),**latest}
    result["anci_instruments"]=[{k:r.get(k) for k in ("title","url","published_at","organization","record_type","editorial_status")} for r in sorted((r for r in records if r.get("record_type")=="norma" and ("anci" in normalized(r.get("source_id") or "") or "agencia nacional de ciberseguridad" in normalized(r.get("organization") or "")) and editorial_eligible(r)),key=lambda r:r.get("published_at") or "",reverse=True)[:30]]
    result["datacenter_evidence"]=read_json(DATA/"curated/datacenter_evidence.json",{})
    territories=read_json(SITE/"data/territories.geojson",{})
    result["datacenter_geography"]=datacenter_geography(items.values(),territories.get("features",[]))
    result["datacenter_public_benchmark"]=read_json(DATA/"curated/datacenter_public_benchmark.json",{})
    atomic_json(SITE/"data/sector-intelligence.json",result)
    return result

def panel(key):
    if key not in KEYS:return ""
    return f'<section class="sector-intelligence" data-sector="{key}" aria-labelledby="intel-heading"><h2 id="intel-heading">Inteligencia sectorial</h2><p class="intel-loading" role="status">Cargando indicadores y fuentes…</p><noscript><p>Los indicadores interactivos requieren JavaScript. Los documentos y tablas del observatorio permanecen disponibles abajo.</p></noscript></section>'
