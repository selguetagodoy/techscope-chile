"""Static executive dashboard, derived only from the public indexed corpus."""
from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo
from .storage import atomic_text, read_json
from .navigation import header, BASE

def build_dashboard(site, now):
    def e(x): return escape(str(x),quote=True)
    def card(title,value,note,url):
        return f'<article class="intel-card"><h3>{e(title)}</h3><strong class="intel-value">{e(value)}</strong><p>{e(note)}</p><a href="{e(url)}">Explorar datos</a></article>'
    sectors=[("Ciberseguridad","ciberseguridad"),("IA y datos personales","ia-datos"),("Economía digital","economia-digital"),("Data Centers","data-centers"),("Telecomunicaciones","telecomunicaciones"),("Inteligencia empresarial","inteligencia-empresarial")]
    d=read_json(site/"data/sector-intelligence.json",{})
    status=read_json(site/"data/source_status.json",{})
    sources=status.get("sources",[])
    active=sum(x.get("status")=="active" for x in sources)
    descriptions={"ciberseguridad":"Alertas, normas y obligaciones de seguridad digital.","ia-datos":"Gobernanza de IA, privacidad y protección de datos.","economia-digital":"Plataformas, competencia y servicios digitales.","data-centers":"Infraestructura, permisos y mercado.","telecomunicaciones":"Conectividad, espectro y redes.","inteligencia-empresarial":"Inversiones y movimientos corporativos."}
    stamp=datetime.fromisoformat((status.get("generated_at") or now.isoformat()).replace("Z","+00:00")).astimezone(ZoneInfo("America/Santiago"))
    months=("ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic")
    cut=f"{stamp.day} {months[stamp.month-1]} {stamp.year}, {stamp:%H:%M} h Chile"
    panels=[]
    for label,key in sectors:
        doc=read_json(site/"data"/f"sector-{key}.json",{})
        panels.append(card(label,doc.get("count",0),descriptions[key],"../"+key+"/"))
    alerts=d.get("documentary_indicators",{}).get("cyber_alerts",[])
    ai=d.get("documentary_indicators",{}).get("ai_regulation",[])
    extra=card("Fuentes activas",f"{active}/{len(sources)}","Estado de la última captura, no cobertura exhaustiva.","../fuentes/")
    extra+=card("Expedientes ambientales",len(d.get("seia",{}).get("items",[])),"Expedientes nominales únicos; no centros operativos.","../data-centers/")
    for label,rows,link in [("Alertas CSIRT indexadas",alerts,"../ciberseguridad/"),("Documentos IA y datos",ai,"../ia-datos/")]:
        if rows:
            extra+=card(label,rows[-1]["value"],rows[-1]["period"]+" | publicaciones capturadas, no universo de eventos",link)
    def bars(title,rows,description):
        if not rows:return ""
        peak=max(1,max(row["value"] for row in rows))
        points="".join(f'<li><span>{e(row["period"])}</span><meter min="0" max="{peak}" value="{row["value"]}" aria-label="{e(row["period"])}: {row["value"]}"></meter><strong>{row["value"]}</strong></li>' for row in rows)
        return f'<article class="intel-card dashboard-chart"><h3>{e(title)}</h3><ul class="dashboard-bars">{points}</ul><p class="data-note">{e(description)}</p></article>'
    charts=bars("Alertas públicas CSIRT por mes",alerts,"Alertas indexadas; no equivale a incidentes.")+bars("Actividad normativa de IA y datos",ai,"Documentos indexados por mes; no equivale a adopción de IA.")
    page=f"""<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dashboard ejecutivo | TechScope Chile</title><meta name="description" content="Indicadores documentales y sectoriales de TechScope Chile"><link rel="canonical" href="{BASE}dashboard/"><link rel="stylesheet" href="../assets/styles.css"><link rel="stylesheet" href="../assets/fonts.css"><link rel="stylesheet" href="../assets/sector-intelligence.css?v=20261130-premiumsector3"><script src="../assets/navigation.js" defer></script></head><body><a class="skip-link" href="#main">Saltar al contenido</a>{header("../","dashboard")}<main id="main" class="wrap sector-main premium-sector" data-observatory="dashboard"><div class="sector-intro"><div class="eyebrow">TechScope Chile / indicadores</div><h1>Dashboard ejecutivo</h1><p>Panorama de la cobertura documental y la infraestructura digital.</p><p class="data-note">Corte de datos: {e(cut)}. Las cifras de documentos no representan universos de mercado.</p></div><section class="sector-intelligence"><h2>Indicadores de cobertura</h2><div class="intel-grid">{extra}</div><h2>Evolución documental</h2><div class="intel-grid dashboard-charts">{charts}</div><h2>Observatorios</h2><div class="intel-grid">{"".join(panels)}</div><p class="data-note">Un documento puede pertenecer a más de un observatorio. Los recuentos no representan universos sectoriales.</p><h2>Explorar series y fuentes</h2><p><a href="../datos/">Estadísticas y atlas</a> | <a href="../comparador/">Comparador histórico</a> | <a href="../calendario/">Agenda y plazos</a> | <a href="../fuentes/">Fuentes y metodología</a></p></section></main></body></html>"""
    atomic_text(site/"dashboard/index.html",page)
