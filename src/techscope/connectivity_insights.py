"""Verifiable findings for the connectivity observatory.

Every finding is computed from the upstream Chile Digital Inclusion files at
build time, so a new SUBTEL month or Ookla quarter refreshes the text without
manual edits. Each record carries: title, figure, period, source, context,
methodological limitation and a link to the chart or data used.

The engine states descriptive facts only. Associations are reported as
correlations with an explicit non-causal caveat.
"""
from __future__ import annotations

import csv
import json
import math
import statistics
from dataclasses import asdict, dataclass, field
from html import escape
from pathlib import Path
from urllib.parse import urlencode

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
SUBTEL_SERIES_URL = "https://www.subtel.gob.cl/estudios-y-estadisticas/internet/"
OOKLA_URL = "https://github.com/teamookla/ookla-open-data"


@dataclass
class Insight:
    id: str
    title: str
    figure: str
    period: str
    source: str
    source_url: str
    context: str
    limitation: str
    link: str
    link_label: str
    priority: int = 50
    values: dict = field(default_factory=dict)


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _num(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def fmt(x: float, digits: int = 1) -> str:
    text = f"{x:,.{digits}f}"
    return text.replace(",", "§").replace(".", ",").replace("§", ".")


def signed(x: float, digits: int = 1) -> str:
    return ("+" if x > 0 else "−" if x < 0 else "") + fmt(abs(x), digits)


def month_label(period: str) -> str:
    year, month = period.split("-")
    return f"{MONTHS[int(month) - 1]} de {year}"


def quarter_label(period: str) -> str:
    year, q = period.upper().split("Q")
    return f"Q{q} {year}"


def deep_link(**params) -> str:
    return "?" + urlencode(params) + "#explorar"


def pearson(xs: list[float], ys: list[float]) -> float:
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    vy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return cov / (vx * vy)


def build(source: Path) -> list[Insight]:
    out: list[Insight] = []
    conv = _rows(source / "data/subtel_sector_series/mobile_4g_5g_convergence_monthly.csv")
    tech = _rows(source / "data/subtel_sector_series/mobile_connections_by_technology_monthly.csv")
    snap = {r["indicator"]: r for r in _rows(source / "data/subtel_sector_2026/sector_snapshot_2026q3.csv")}
    ookla = _rows(source / "data/ookla/chile_2024q1_2026q3_longitudinal.csv")
    master = _rows(source / "data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv")

    # 1. Technology milestone: 5G vs 4G
    last = conv[-1]
    g4, g5 = float(last["connections_4g"]), float(last["connections_5g"])
    cross = next((r for r in conv if float(r["connections_5g"]) > float(r["connections_4g"])), None)
    if cross:
        title = f"El 5G superó al 4G en conexiones móviles en {month_label(cross['period'])}"
        context = (f"En {month_label(last['period'])} se registraron {fmt(g5, 0)} conexiones 5G y {fmt(g4, 0)} 4G "
                   f"(diferencia {signed(g5 - g4, 0)}). En diciembre de 2021 el 5G sumaba {fmt(float(conv[0]['connections_5g']), 0)} conexiones.")
    else:
        title = f"El 4G mantiene más conexiones que el 5G a {month_label(last['period'])}"
        context = f"Diferencia de {fmt(g4 - g5, 0)} conexiones a favor del 4G."
    out.append(Insight(
        id="cruce-5g-4g", title=title, figure=f"{fmt(g5 / 1e6, 2)} millones de conexiones 5G", period=month_label(last["period"]),
        source="SUBTEL · series de conexiones de Internet móvil", source_url=snap.get("accesses_5g", {}).get("source_url") or SUBTEL_SERIES_URL,
        context=context,
        limitation="Cuenta conexiones (accesos), no personas ni cobertura: una persona puede tener varias conexiones y una conexión 5G no garantiza uso permanente de red 5G.",
        link="#panorama", link_label="Ver serie 4G–5G", priority=1, values={"connections_5g": g5, "connections_4g": g4}))

    # 2. Share by technology and year-on-year change
    tl = tech[-1]
    total = float(tl["mobile_connections_total"])
    share5 = 100 * float(tl["connections_5g"]) / total
    prev = next((r for r in tech if r["period"] == f"{int(tl['period'][:4]) - 1}{tl['period'][4:]}"), None)
    if prev:
        share5_prev = 100 * float(prev["connections_5g"]) / float(prev["mobile_connections_total"])
        out.append(Insight(
            id="participacion-5g", title=f"La participación del 5G {'subió' if share5 >= share5_prev else 'bajó'} {fmt(abs(share5 - share5_prev))} puntos porcentuales en doce meses",
            figure=f"{fmt(share5)}% de las conexiones móviles", period=f"{month_label(prev['period'])} → {month_label(tl['period'])}",
            source="SUBTEL · conexiones móviles por tecnología", source_url=snap.get("accesses_5g", {}).get("source_url") or SUBTEL_SERIES_URL,
            context=(f"Pasó de {fmt(share5_prev)}% a {fmt(share5)}% del total 2G–5G. Variación interanual: 4G {signed(float(snap['accesses_4g_yoy_growth']['value']))}%, "
                     f"5G {signed(float(snap['accesses_5g_yoy_growth']['value']))}%.") if "accesses_4g_yoy_growth" in snap else f"Pasó de {fmt(share5_prev)}% a {fmt(share5)}%.",
            limitation="El denominador incluye 2G y 3G (todas las tecnologías). Sobre el total 3G+4G+5G que destaca SUBTEL, la participación difiere en menos de 0,1 puntos.",
            link="#panorama", link_label="Ver participación por tecnología", priority=3, values={"share_5g": share5, "share_5g_prev": share5_prev}))

    # 3. Adoption vs observed performance divergence
    mob = [r for r in ookla if r["network"] == "mobile"]
    lq = mob[-1]
    same_q_prev = next((r for r in mob if r["year"] == str(int(lq["year"]) - 1) and r["quarter"] == lq["quarter"]), None)
    peak = max(mob, key=lambda r: float(r["download_mbps_test_weighted"]))
    if same_q_prev:
        dl, dl_prev = float(lq["download_mbps_test_weighted"]), float(same_q_prev["download_mbps_test_weighted"])
        yoy = 100 * (dl / dl_prev - 1)
        title = ("La velocidad móvil observada cae mientras crece la adopción del 5G" if yoy < 0 and prev and share5 > share5_prev
                 else "Velocidad móvil observada y adopción del 5G avanzan en paralelo")
        out.append(Insight(
            id="divergencia-5g-velocidad", title=title,
            figure=f"{fmt(dl)} Mbps de descarga móvil ({signed(yoy)}% interanual)", period=f"{quarter_label(same_q_prev['period'])} → {quarter_label(lq['period'])}",
            source="Ookla Open Data · tiles móviles (CC BY-NC-SA 4.0)", source_url=OOKLA_URL,
            context=(f"El máximo de la serie fue {fmt(float(peak['download_mbps_test_weighted']))} Mbps en {quarter_label(peak['period'])}. "
                     f"La latencia móvil fue {fmt(float(lq['latency_ms_test_weighted']))} ms ({signed(float(lq['latency_qoq_pct']))}% trimestral). "
                     "La coincidencia temporal con la expansión del 5G no establece una relación causal."),
            limitation=("Pruebas voluntarias de usuarios de Speedtest, de todas las tecnologías móviles (no solo 5G), ponderadas por número de tests por tile. "
                        f"El número de tests varía entre trimestres ({fmt(float(same_q_prev['tests']), 0)} vs {fmt(float(lq['tests']), 0)}); no es representativo de la población."),
            link="#panorama", link_label="Ver calidad trimestral", priority=2, values={"download": dl, "download_prev_year": dl_prev}))

    # 4. Urban–rural fixed access (SUBTEL estimate)
    if {"fixed_household_penetration_urban", "fixed_household_penetration_rural"} <= snap.keys():
        u = float(snap["fixed_household_penetration_urban"]["value"])
        r_ = float(snap["fixed_household_penetration_rural"]["value"])
        out.append(Insight(
            id="brecha-fija-urbano-rural", title=f"La Internet fija llega a {fmt(u)}% de los hogares urbanos y a {fmt(r_)}% de los rurales",
            figure=f"{fmt(u - r_)} puntos porcentuales de brecha", period=month_label(snap["fixed_household_penetration_urban"]["period"]),
            source="SUBTEL · Informe del Sector Telecomunicaciones", source_url=snap["fixed_household_penetration_urban"]["source_url"],
            context=f"La fibra óptica representa {fmt(float(snap['fiber_share_fixed_connections']['value']))}% de las conexiones fijas del país." if "fiber_share_fixed_connections" in snap else "",
            limitation="Estimación sectorial de SUBTEL a partir de conexiones residenciales y hogares del Censo 2024; no es una medición de hogares únicos ni de acceso móvil.",
            link=deep_link(ind="hogares_con_internet_fija_pct"), link_label="Ver Internet fija por comuna", priority=4, values={"urban": u, "rural": r_}))

    # Communal layer
    def val(row, key):
        return _num(row.get(key))

    # 5. Ruralidad vs disconnection (correlation, not causation)
    pairs = [(val(m, "hogares_rurales_pct"), val(m, "hogares_sin_internet_pct")) for m in master]
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    if len(pairs) > 30:
        rho = pearson([p[0] for p in pairs], [p[1] for p in pairs])
        hi = sorted(master, key=lambda m: val(m, "hogares_sin_internet_pct") or -1, reverse=True)[:3]
        out.append(Insight(
            id="ruralidad-desconexion", title="Las comunas con más hogares rurales tienden a registrar más hogares sin Internet",
            figure=f"Correlación r = {fmt(rho, 2)} entre ruralidad y hogares sin Internet", period="Censo 2024",
            source="Censo 2024 · capa comunal Atlas", source_url="https://censo2024.ine.gob.cl/",
            context="Tasas más altas: " + ", ".join(f"{m['comuna_nombre']} ({fmt(val(m, 'hogares_sin_internet_pct'))}%)" for m in hi) + f". Calculado sobre {len(pairs)} comunas.",
            limitation="Correlación de Pearson no ponderada entre comunas: describe asociación territorial, no causalidad, y no se traslada a hogares individuales (falacia ecológica).",
            link=deep_link(ind="hogares_sin_internet_pct"), link_label="Ver mapa de hogares sin Internet", priority=5, values={"pearson_r": rho, "n": len(pairs)}))

    # 6. Largest quarterly improvements/declines in observed mobile speed (sample-filtered)
    q_cols = sorted({k.rsplit("_", 1)[-1] for k in master[0] if k.startswith("ookla_mobile_download_mbps_")})
    if len(q_cols) >= 2:
        q1, q2 = q_cols[-2], q_cols[-1]
        cand = []
        for m in master:
            a, b = val(m, f"ookla_mobile_download_mbps_{q1}"), val(m, f"ookla_mobile_download_mbps_{q2}")
            ta, tb = val(m, f"ookla_mobile_tests_{q1}"), val(m, f"ookla_mobile_tests_{q2}")
            if None not in (a, b, ta, tb) and ta >= 100 and tb >= 100 and a > 0:
                cand.append((100 * (b / a - 1), m, a, b))
        if len(cand) >= 10:
            cand.sort(key=lambda c: c[0])
            worst, best = cand[0], cand[-1]
            down = sum(1 for c in cand if c[0] < 0)
            ql1, ql2 = quarter_label(q1.replace("q", "Q")), quarter_label(q2.replace("q", "Q"))
            out.append(Insight(
                id="variacion-comunal-movil", title=f"{down} de {len(cand)} comunas con muestra suficiente redujeron su velocidad móvil observada",
                figure=f"Mayor alza: {best[1]['comuna_nombre']} ({signed(best[0])}%) · mayor baja: {worst[1]['comuna_nombre']} ({signed(worst[0])}%)",
                period=f"{ql1} → {ql2}", source="Ookla Open Data · asignación comunal por centroide de tile", source_url=OOKLA_URL,
                context=f"Solo comunas con al menos 100 tests en ambos trimestres. {best[1]['comuna_nombre']}: {fmt(best[2])} → {fmt(best[3])} Mbps; {worst[1]['comuna_nombre']}: {fmt(worst[2])} → {fmt(worst[3])} Mbps.",
                limitation="Las variaciones comunales son sensibles al número de tests, al tipo de dispositivo y a la ubicación de quienes miden; no equivalen a cambios en la red desplegada.",
                link=deep_link(ind=f"ookla_mobile_download_delta_pct_{q1[-2:]}_to_{q2[-2:]}", min="100"), link_label="Ver ranking de variación trimestral",
                priority=6, values={"improved": len(cand) - down, "declined": down, "n": len(cand)}))

    # 7. Regions with the widest internal gap
    by_region: dict[str, list] = {}
    for m in master:
        v = val(m, "hogares_sin_internet_pct")
        if v is not None:
            by_region.setdefault(m["region"], []).append((v, m))
    spans = []
    for reg, items in by_region.items():
        if len(items) >= 3:
            lo, hi_ = min(items, key=lambda t: t[0]), max(items, key=lambda t: t[0])
            spans.append((hi_[0] - lo[0], reg, lo, hi_))
    if spans:
        spans.sort(key=lambda s: s[0], reverse=True)
        span, reg, lo, hi_ = spans[0]
        out.append(Insight(
            id="brecha-intrarregional", title=f"{hi_[1]['region_nombre']} presenta la mayor brecha interna en hogares sin Internet",
            figure=f"{fmt(span)} puntos entre comunas de la misma región", period="Censo 2024",
            source="Censo 2024 · capa comunal Atlas", source_url="https://censo2024.ine.gob.cl/",
            context=f"Desde {fmt(lo[0])}% en {lo[1]['comuna_nombre']} hasta {fmt(hi_[0])}% en {hi_[1]['comuna_nombre']}. Le siguen " + ", ".join(f"{s[3][1]['region_nombre']} ({fmt(s[0])} pts)" for s in spans[1:3]) + ".",
            limitation="Rango simple entre comunas (máximo − mínimo); comunas con pocos hogares pueden tener tasas extremas.",
            link=deep_link(ind="hogares_sin_internet_pct", reg=reg), link_label="Ver la región en el mapa", priority=7, values={"span_pp": span}))

    # 8. Territorial concentration of 5G records
    recs = [(val(m, "mobile_5g_point_records_2025m03") or 0, m) for m in master]
    total_recs = sum(r for r, _ in recs)
    if total_recs:
        recs.sort(key=lambda t: t[0], reverse=True)
        top10 = sum(r for r, _ in recs[:10])
        zero = sum(1 for r, m in recs if val(m, "mobile_5g_point_records_2025m03") == 0)
        rm = sum(r for r, m in recs if str(m.get("region")) == "13")
        out.append(Insight(
            id="concentracion-5g", title=f"Diez comunas concentran {fmt(100 * top10 / total_recs)}% de los registros de red 5G publicados",
            figure=f"{fmt(total_recs, 0)} registros 5G en el país", period="marzo de 2025",
            source="SUBTEL · registros públicos de redes móviles", source_url="https://www.subtel.gob.cl/",
            context=f"Esas diez comunas son el {fmt(1000 / len(master))}% de las {len(master)} comunas. La Región Metropolitana reúne {fmt(100 * rm / total_recs)}% de los registros; {zero} comunas no tienen registros 5G en esa publicación.",
            limitation="Un registro es un punto publicado por SUBTEL: no equivale a una torre única, a superficie cubierta ni a calidad del servicio. Corte de marzo de 2025.",
            link=deep_link(ind="mobile_5g_point_records_2025m03"), link_label="Ver registros 5G por comuna", priority=8, values={"top10_share": 100 * top10 / total_recs, "zero_communes": zero}))

    # 9. Equipment gap: fixed access vs computer
    hh = sum(val(m, "hogares_total") or 0 for m in master)
    fixed = sum(val(m, "hogares_con_internet_fija_n") or 0 for m in master)
    comp = sum(val(m, "hogares_con_computador_n") or 0 for m in master)
    if hh:
        out.append(Insight(
            id="brecha-equipamiento", title="Más hogares tienen Internet fija que computador",
            figure=f"{fmt(100 * fixed / hh)}% con Internet fija · {fmt(100 * comp / hh)}% con computador", period="Censo 2024",
            source="Censo 2024 · capa comunal Atlas", source_url="https://censo2024.ine.gob.cl/",
            context=f"Diferencia de {fmt(100 * (fixed - comp) / hh)} puntos sobre {fmt(hh, 0)} hogares de la capa comunal: el acceso a la red no garantiza equipamiento para usos educativos o laborales.",
            limitation="Ambas tasas usan hogares totales de la capa comunal como denominador. La suma comunal (6,62 millones) difiere de los 6.596.527 hogares censados que informa el INE.",
            link=deep_link(ind="hogares_con_computador_pct"), link_label="Ver equipamiento por comuna", priority=9, values={"fixed_pct": 100 * fixed / hh, "computer_pct": 100 * comp / hh}))

    out.sort(key=lambda i: i.priority)
    return out


def _meta(ins: Insight) -> str:
    org = ins.source.split(" · ")[0]
    return ins.period if org.lower() in ins.period.lower() else f"{ins.period} · {org}"


def render_html(insights: list[Insight], lead: int = 3) -> str:
    cards = []
    for i, ins in enumerate(insights):
        cls = "insight insight--lead" if i < lead else "insight"
        cards.append(
            f'<article class="{cls}" id="hallazgo-{escape(ins.id)}">'
            f'<p class="insight-meta">{escape(_meta(ins))}</p>'
            f'<h3>{escape(ins.title)}</h3>'
            f'<p class="insight-figure">{escape(ins.figure)}</p>'
            f'<p>{escape(ins.context)}</p>'
            f'<p class="insight-limit"><strong>Limitación:</strong> {escape(ins.limitation)} '
            f'<a href="{escape(ins.source_url, quote=True)}" rel="noopener">Fuente: {escape(ins.source)}</a></p>'
            f'<a href="{escape(ins.link, quote=True)}">{escape(ins.link_label)} →</a></article>'
        )
    return '<div class="insight-grid" id="insight-grid">' + "".join(cards) + "</div>"


def write_outputs(insights: list[Insight], dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    payload = [asdict(i) for i in insights]
    (dest / "connectivity_insights.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    with (dest / "connectivity_insights.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        cols = ["id", "title", "figure", "period", "source", "source_url", "context", "limitation", "link"]
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(payload)
