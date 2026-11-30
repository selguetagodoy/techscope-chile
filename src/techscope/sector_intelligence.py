"""Small, auditable sector data export for the specialized public panels."""
from .storage import DATA, SITE, read_json, atomic_json
from .editorial import normalized, editorial_eligible

KEYS = {"inteligencia-empresarial","data-centers","telecomunicaciones","economia-digital","ia-datos","ciberseguridad"}
FIELDS = ("project_id","title","owner","region","commune","status","date","investment_usd","electrical_capacity_mw","water_volume_m3","water_source","url")
SECTOR_TERMS = ("data center","telecomunic","tecnolog","digital","inteligencia artificial","fintech")
BUSINESS_TERMS = ("adquisici","fusion","inversi","asociaci","alianza","concentracion","financiamiento","expansion","capital")
def business_record(record):
    title=normalized(record.get("title") or "")
    return editorial_eligible(record) and any(x in title for x in SECTOR_TERMS) and (any(x in title for x in BUSINESS_TERMS) or (record.get("source_id")=="investchile-blog" and any(x in title for x in ("pone en marcha","inaugur","instal","lanzamiento"))))

def build_snapshot(records):
    curated=read_json(DATA/"curated/sector_intelligence.json",{})
    seia=read_json(DATA/"datasets/sea-e-seia-datacenters.json",{})
    items={str(r["project_id"]):r for r in seia.get("items",[]) if r.get("project_id")}
    pub=read_json(DATA/"curated/public_signals.json",{})
    framework=read_json(DATA/"curated/regulatory_framework.json",[])
    commerce=next((x for x in read_json(DATA/"datasets/bcch-online.json",{}).get("indicators",[]) if x.get("id")=="bcch-online-share"),{})
    recent=sorted((r for r in records if business_record(r)),key=lambda x:x.get("published_at") or "",reverse=True)[:30]
    result={**curated,"seia":{"captured_at":seia.get("captured_at"),"source_url":seia.get("source_url"),"items":[{k:r.get(k) for k in FIELDS} for r in items.values()]},"telecom":read_json(DATA/"curated/telecom_dashboard.json",{}),"commerce":commerce,"associations":[x for x in pub.get("accounts",[]) if x.get("kind")=="Gremial"],"obligations":read_json(DATA/"curated/cyber_obligations.json",{}).get("items",[]),"ai_framework":[x for x in framework if x.get("sector")=="ia-datos"],"business_records":[{k:r.get(k) for k in ("title","url","published_at","organization","record_type","editorial_status")} for r in recent]}
    employment=read_json(DATA/"datasets/ine-employment-ict.json",{})
    result["employment_series"]=employment
    values=employment.get("observations",[])
    if values:
        latest=values[-1]
        result["employment"]={**result.get("employment",{}),**latest}
    result["anci_instruments"]=[{k:r.get(k) for k in ("title","url","published_at","organization","record_type","editorial_status")} for r in sorted((r for r in records if r.get("record_type")=="norma" and ("anci" in normalized(r.get("source_id") or "") or "agencia nacional de ciberseguridad" in normalized(r.get("organization") or "")) and editorial_eligible(r)),key=lambda r:r.get("published_at") or "",reverse=True)[:30]]
    atomic_json(SITE/"data/sector-intelligence.json",result)
    return result

def panel(key):
    if key not in KEYS:return ""
    return f'<section class="sector-intelligence" data-sector="{key}" aria-labelledby="intel-heading"><h2 id="intel-heading">Inteligencia sectorial</h2><p class="intel-loading" role="status">Cargando indicadores y fuentes…</p><noscript><p>Los indicadores interactivos requieren JavaScript. Los documentos y tablas del observatorio permanecen disponibles abajo.</p></noscript></section>'
