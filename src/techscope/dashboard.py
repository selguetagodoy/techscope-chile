"""Static executive dashboard, derived only from the public indexed corpus."""
from html import escape
from .storage import atomic_text, read_json
from .navigation import header, BASE

def build_dashboard(site, now):
    def e(x): return escape(str(x),quote=True)
    def card(title,value,note,url):
        return f'<article class="intel-card"><h3>{e(title)}</h3><strong class="intel-value">{e(value)}</strong><p>{e(note)}</p><a href="{e(url)}">Explorar datos</a></article>'
    sectors=[("Ciberseguridad","ciberseguridad"),("IA y datos personales","ia-datos"),("Economia digital","economia-digital"),("Data Centers","data-centers"),("Telecomunicaciones","telecomunicaciones"),("Inteligencia empresarial","inteligencia-empresarial")]
    d=read_json(site/"data/sector-intelligence.json",{})
    status=read_json(site/"data/source_status.json",{})
    sources=status.get("sources",[])
    active=sum(x.get("status")=="active" for x in sources)
    panels=[]
    for label,key in sectors:
        doc=read_json(site/"data"/f"sector-{key}.json",{})
        panels.append(card(label,doc.get("count",0),"Documentos indexados; un registro puede pertenecer a varios observatorios.","../"+key+"/"))
    alerts=d.get("documentary_indicators",{}).get("cyber_alerts",[])
    ai=d.get("documentary_indicators",{}).get("ai_regulation",[])
    extra=card("Fuentes activas",f"{active}/{len(sources)}","Estado de la ultima captura, no cobertura exhaustiva.","../fuentes/")
    extra+=card("Expedientes ambientales",len(d.get("seia",{}).get("items",[])),"Expedientes nominales unicos; no centros operativos.","../data-centers/")
    for label,rows,link in [("Alertas CSIRT indexadas",alerts,"../ciberseguridad/"),("Documentos IA y datos",ai,"../ia-datos/")]:
        if rows:
            extra+=card(label,rows[-1]["value"],rows[-1]["period"]+" | publicaciones capturadas, no universo de eventos",link)
    page=f"""<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dashboard ejecutivo | TechScope Chile</title><meta name="description" content="Indicadores documentales y sectoriales de TechScope Chile"><link rel="canonical" href="{BASE}dashboard/"><link rel="stylesheet" href="../assets/styles.css"><link rel="stylesheet" href="../assets/fonts.css"><link rel="stylesheet" href="../assets/sector-intelligence.css?v=20261130-premiumsector3"><script src="../assets/navigation.js" defer></script></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header("../","dashboard")}<main id="main" class="wrap sector-main premium-sector" data-observatory="dashboard"><div class="sector-intro"><div class="eyebrow">TechScope Chile / indicadores</div><h1>Dashboard ejecutivo</h1><p>Panorama de la cobertura documental y la infraestructura digital.</p><p class="data-note">Corte de datos: {e(status.get("generated_at") or now.isoformat())}. Las cifras de documentos no representan universos de mercado.</p></div><section class="sector-intelligence"><h2>Indicadores de cobertura</h2><div class="intel-grid">{extra}</div><h2>Observatorios</h2><div class="intel-grid">{"".join(panels)}</div><h2>Explorar series y fuentes</h2><p><a href="../datos/">Estadisticas y atlas</a> | <a href="../comparador/">Comparador historico</a> | <a href="../calendario/">Agenda y plazos</a> | <a href="../fuentes/">Fuentes y metodologia</a></p></section></main></body></html>"""
    atomic_text(site/"dashboard/index.html",page)
