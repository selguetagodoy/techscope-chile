"""Dark Signal homepage: render compact, source-bound indicators and a national 5G series."""
from html import escape
from pathlib import Path
import json
from math import isfinite

def read(site, name, default):
    try:
        return json.loads((Path(site)/"data"/name).read_text(encoding="utf8"))
    except (OSError, ValueError):
        return default

def fmt(n):
    return f"{n:,.0f}".replace(",", ".")

def esc(value):
    return escape(str(value), quote=True)

def enrich_home(body, site):
    stats=read(site,"statistics.json",{})
    series=next((i for i in stats.get("indicators",[]) if i.get("id")=="subtel-5g-connections"),{})
    obs=sorted([o for o in series.get("observations",[]) if isinstance(o.get("value"),(int,float)) and isfinite(o["value"]) and o["value"]>=0 and o.get("period")],key=lambda o:o["period"])
    records=read(site,"records.json",None)
    digital=read(site,"digital-inclusion.json",{})
    communes=digital.get("communes")
    cards=[]
    def card(label, value, meta, href):
        cards.append(f'<article class="ds-kpi"><span>{esc(label)}</span><strong>{esc(value)}</strong><small>{esc(meta)}</small><a href="{esc(href)}">Ver datos y fuente</a></article>')
    if obs:
        last=obs[-1]
        prior=next((o for o in obs if o["period"]==str(int(last["period"][:4])-1)+last["period"][4:]),None)
        growth=f' · {100*(last["value"]/prior["value"]-1):+.1f}% interanual'.replace(".",",") if prior and prior["value"] else ""
        card("Conexiones móviles 5G",fmt(last["value"]),f'SUBTEL · {last["period"]}'+growth,"datos/?indicator=subtel-5g-connections")
        mobile=next((i for i in stats.get("indicators",[]) if i.get("id")=="subtel-mobile-internet"),{})
        total=next((o.get("value") for o in mobile.get("observations",[]) if o.get("period")==last["period"]),None)
        if isinstance(total,(int,float)) and total>0 and 0<=last["value"]<=total:
            card("Participación 5G",f'{100*last["value"]/total:.1f}%'.replace(".",","),f'Conexiones 5G / Internet móvil · {last["period"]}',"datos/?indicator=subtel-5g-connections&compare=subtel-mobile-internet")
    if isinstance(communes,list) and communes:
        card("Comunas en el atlas",fmt(len(communes)),"Chile Digital Inclusion · universo territorial","territorio/")
    if isinstance(records,list) and len(cards)<3:
        card("Registros indexados",fmt(len(records)),"TechScope · no equivale a registros validados","radar/")
    if cards:
        pulse='<section class="ds-pulse section" aria-labelledby="ds-pulse-title"><div class="section-heading"><h2 id="ds-pulse-title">Pulso digital</h2><a href="datos/">Explorar datos abiertos</a></div><div class="ds-kpi-grid">'+''.join(cards)+'</div></section>'
        body=body.replace('<!-- editorial-home:start -->','<!-- editorial-home:start -->'+pulse,1)
    if len(obs)>=2:
        points=obs[-24:]; peak=max(o["value"] for o in points) or 1
        ceiling=max(1,((int(peak)+999999)//1000000)*1000000)
        coords=[(44+i*268/(len(points)-1),16+132*(1-o["value"]/ceiling)) for i,o in enumerate(points)]
        line=" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)
        grid="".join(f'<line x1="44" x2="312" y1="{y}" y2="{y}" class="ds-gridline"/>' for y in (16,82,148))
        dots="".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5"><title>{esc(o["period"])}: {fmt(o["value"])}</title></circle>' for (x,y),o in zip(coords,points))
        rows="".join(f'<tr><td>{esc(o["period"])}</td><td>{fmt(o["value"])}</td></tr>' for o in points)
        chart=f'''<section class="ds-series-panel" aria-labelledby="ds-series-title"><p class="ts-kicker">SERIE NACIONAL · SUBTEL</p><h2 id="ds-series-title">Conexiones 5G</h2><p class="ds-series-value">{fmt(points[-1]["value"])}</p><p class="footnote">Conexiones · {esc(points[-1]["period"])}</p><svg class="ds-series-chart" viewBox="0 0 328 178" role="img" aria-label="Conexiones móviles 5G, últimas {len(points)} observaciones nacionales, escala desde cero">{grid}<text x="2" y="20">{ceiling/1000000:g} M</text><text x="25" y="152">0</text><polyline points="{line}"/>{dots}<text x="44" y="169">{esc(points[0]["period"])}</text><text x="312" y="169" text-anchor="end">{esc(points[-1]["period"])}</text></svg><details><summary>Ver observaciones</summary><div class="table-scroll"><table class="data-table"><caption>Conexiones nacionales</caption><thead><tr><th scope="col">Período</th><th scope="col">Conexiones</th></tr></thead><tbody>{rows}</tbody></table></div></details><p class="footnote">No equivale a personas ni a cobertura territorial. <a href="{esc(series.get("source_page") or series.get("source_url") or "datos/")}">Fuente: SUBTEL</a></p><a class="quiet-button" href="datos/">Visualizador completo</a></section>'''
        body=body.replace('<div class="premium-editorial-grid">','<div class="premium-editorial-grid ds-editorial-grid">'+chart,1)
    return body.replace('<nav class="premium-explore"','<nav id="observatorios" class="premium-explore"',1)

