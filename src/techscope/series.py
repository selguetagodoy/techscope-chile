"""Offline SVG charts for the public indicator pages."""
from __future__ import annotations

from html import escape
from pathlib import Path
import re


def safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(value or "serie")).strip("-") or "serie"


def _number(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _period(value: str) -> str:
    value = str(value or "")
    match = re.fullmatch(r"(\d{4})-(\d{2})", value)
    if match:
        months = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
        month = int(match.group(2))
        return f"{months[month - 1]} {match.group(1)}" if 1 <= month <= 12 else value
    quarter = re.fullmatch(r"(\d{4})-T([1-4])", value, re.I)
    if quarter:
        return f"T{quarter.group(2)} {quarter.group(1)}"
    return value


def render_svg(indicator: dict) -> str:
    observations = [
        (str(row.get("period") or ""), float(row["value"]))
        for row in indicator.get("observations", [])
        if row.get("value") is not None and _is_number(row.get("value"))
    ]
    observations.sort(key=lambda row: row[0])
    title = escape(str(indicator.get("title") or "Serie estadística"))
    unit = escape(str(indicator.get("unit") or "Unidad no informada"))
    source = escape(str(indicator.get("source") or "Fuente no declarada"))
    source_url = escape(str(indicator.get("source_url") or ""), quote=True)
    width, height = 860, 390
    left, right, top, bottom = 82, 30, 58, 70
    plot_w, plot_h = width - left - right, height - top - bottom
    colors = {"ink": "#172b3d", "muted": "#5a6b75", "grid": "#dbe2e5", "accent": "#0b746b", "soft": "#e7f2ef"}
    if not observations:
        return _svg_shell(width, height, title, unit, f'<text x="{left}" y="{top + 50}" fill="{colors["muted"]}" font-size="16">No hay observaciones disponibles.</text>', source, source_url)

    # Short series are displayed as period changes, not as a line that implies a trend.
    if len(observations) < 8:
        changes = [(label, (value / observations[i - 1][1] - 1) * 100 if i and observations[i - 1][1] else None, value)
                   for i, (label, value) in enumerate(observations)]
        max_abs = max((abs(change) for _, change, _ in changes if change is not None), default=1) or 1
        row_h = min(46, (plot_h - 18) / len(changes))
        body = []
        for i, (label, change, value) in enumerate(changes):
            y = top + 8 + i * row_h
            name = escape(_period(label))
            body.append(f'<text x="{left}" y="{y + 17:.1f}" fill="{colors["muted"]}" font-size="13">{name}</text>')
            if change is None:
                body.append(f'<text x="{left + 160}" y="{y + 17:.1f}" fill="{colors["muted"]}" font-size="13">Base · {_number(value, 1)} {unit}</text>')
                continue
            bar_x, bar_w = left + 150, plot_w - 265
            w = max(2, min(bar_w, abs(change) / max_abs * bar_w))
            fill = colors["accent"] if change >= 0 else "#b45143"
            body.append(f'<rect x="{bar_x}" y="{y + 3:.1f}" width="{bar_w}" height="18" rx="3" fill="#eef2f3"/>')
            body.append(f'<rect x="{bar_x}" y="{y + 3:.1f}" width="{w:.1f}" height="18" rx="3" fill="{fill}"/>')
            body.append(f'<text x="{bar_x + bar_w + 12}" y="{y + 17:.1f}" fill="{colors["ink"]}" font-size="13" font-weight="600">{_number(change, 1)}% · {_number(value, 1)} {unit}</text>')
        return _svg_shell(width, height, title, "Variación entre períodos", "".join(body), source, source_url)

    vals = [v for _, v in observations]
    low, high = min(vals), max(vals)
    span = high - low
    pad = span * 0.12 if span else max(abs(high) * 0.1, 1)
    low, high = low - pad, high + pad
    x = lambda i: left + i * plot_w / max(1, len(vals) - 1)
    y = lambda v: top + (high - v) * plot_h / (high - low)
    body = []
    for tick in range(5):
        value = high - (high - low) * tick / 4
        yy = top + plot_h * tick / 4
        body.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{left + plot_w}" y2="{yy:.1f}" stroke="{colors["grid"]}" stroke-dasharray="3 5"/>')
        body.append(f'<text x="{left - 10}" y="{yy + 4:.1f}" text-anchor="end" fill="{colors["muted"]}" font-size="12">{_number(value, 1)}</text>')
    points = " ".join(f"{x(i):.1f},{y(value):.1f}" for i, value in enumerate(vals))
    body.append(f'<polyline points="{points}" fill="none" stroke="{colors["accent"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    annotations=indicator.get("annotations") or ([{"year":"2021","label":"Inicio del despliegue 5G"}] if indicator.get("id")=="subtel-5g-connections" else [])
    for marker in annotations:
        year=str(marker.get("year") or marker.get("period") or "")
        index=next((i for i,(period,_) in enumerate(observations) if period.startswith(year)),None)
        if index is None:continue
        xx=x(index); label=escape(str(marker.get("label") or "Hito"))
        body.append(f'<line x1="{xx:.1f}" y1="{top}" x2="{xx:.1f}" y2="{top+plot_h}" stroke="#a55f37" stroke-dasharray="4 4"/>')
        body.append(f'<text x="{min(xx+6,left+plot_w-155):.1f}" y="{top+14}" fill="#8b4b2d" font-size="11">{label}</text>')
    last_x, last_y = x(len(vals) - 1), y(vals[-1])
    body.append(f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="5" fill="{colors["accent"]}" stroke="#fff" stroke-width="2"/>')
    step = max(1, (len(observations) - 1) // 4)
    indices = sorted(set([0, *range(step, len(observations) - 1, step), len(observations) - 1]))
    for i in indices:
        anchor = "start" if i == 0 else "end" if i == len(observations) - 1 else "middle"
        body.append(f'<text x="{x(i):.1f}" y="{top + plot_h + 23}" text-anchor="{anchor}" fill="{colors["muted"]}" font-size="12">{escape(_period(observations[i][0]))}</text>')
    change = _year_change(observations, indicator.get("frequency"))
    if change is not None:
        label = "Variación interanual " + ("+" if change >= 0 else "") + _number(change, 1) + "%"
        body.append(f'<rect x="{left}" y="18" width="180" height="26" rx="13" fill="{colors["soft"]}"/>')
        body.append(f'<text x="{left + 12}" y="36" fill="{colors["accent"]}" font-size="12" font-weight="600">{escape(label)}</text>')
    return _svg_shell(width, height, title, unit, "".join(body), source, source_url)


def _is_number(value) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _year_change(rows, frequency):
    if not rows or frequency not in {"mensual", "trimestral", "anual"}:
        return None
    steps = {"mensual": 12, "trimestral": 4, "anual": 1}[frequency]
    if len(rows) <= steps:
        return None
    current = rows[-1][1]
    base = rows[-steps - 1][1]
    return (current / base - 1) * 100 if base else None


def _svg_shell(width, height, title, unit, body, source, source_url):
    link = f'<a href="{source_url}"><text x="82" y="371" fill="#0b746b" font-size="12">Fuente: {source} ↗</text></a>' if source_url else f'<text x="82" y="371" fill="#5a6b75" font-size="12">Fuente: {source}</text>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Serie: {title}. Unidad: {unit}">'
            f'<rect width="100%" height="100%" fill="#fff"/><text x="82" y="30" fill="#172b3d" font-family="Inter,Arial,sans-serif" font-size="16" font-weight="600">{title}</text>'
            f'<text x="82" y="50" fill="#5a6b75" font-family="Inter,Arial,sans-serif" font-size="12">{unit}</text>'
            f'<g font-family="Inter,Arial,sans-serif">{body}</g>{link}</svg>')


def write_series_svgs(indicators: list[dict], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    wanted = set()
    for indicator in indicators:
        name = safe_id(indicator.get("id"))
        wanted.add(name + ".svg")
        (output / (name + ".svg")).write_text(render_svg(indicator), encoding="utf-8")
    for path in output.glob("*.svg"):
        if path.name not in wanted:
            path.unlink()
