from __future__ import annotations

import json
from datetime import datetime

from .common import FetchError, get_url

INDICATORS = [
    ("BX.GSR.CCIS.CD", "Exportaciones de servicios TIC", "USD corrientes"),
    ("BX.GSR.CCIS.ZS", "Servicios TIC en las exportaciones de servicios", "% de exportaciones de servicios"),
    ("TX.VAL.ICTG.ZS.UN", "Bienes TIC en las exportaciones de bienes", "% de exportaciones de bienes"),
    ("IT.NET.USER.ZS", "Personas que usan Internet", "% de la población"),
    ("IT.NET.BBND.P2", "Suscripciones de banda ancha fija", "suscripciones por cada 100 personas"),
    ("IT.CEL.SETS.P2", "Suscripciones móviles celulares", "suscripciones por cada 100 personas"),
]


def fetch(source: dict, state: dict, now: datetime, previous: dict | None = None):
    previous_indicators = {x.get("id"): x for x in (previous or {}).get("indicators", [])}
    output = []
    for code, title, unit in INDICATORS:
        url = f"{source['url'].rstrip('/')}/{code}"
        body, _ = get_url(url, state, f"{source['id']}:{code}", params={"format": "json", "per_page": 100})
        if body is None:
            if code in previous_indicators:
                output.append(previous_indicators[code])
                continue
            raise FetchError(f"La API del Banco Mundial no entregó una copia anterior para {code}.")
        try:
            payload = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise FetchError(f"Respuesta JSON inválida para el indicador {code}.") from exc
        if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
            raise FetchError(f"Estructura no reconocida de la API del Banco Mundial para {code}.")
        observations = [{"period": str(row.get("date")), "value": row.get("value")} for row in payload[1] if row.get("value") is not None]
        observations.sort(key=lambda x: x["period"])
        if not observations:
            raise FetchError(f"La API del Banco Mundial no devolvió observaciones para {code}.")
        output.append({
            "id": code, "title": title, "unit": unit, "frequency": "anual",
            "territorial_level": "país", "source": "Banco Mundial · World Development Indicators",
            "source_url": f"https://api.worldbank.org/v2/country/CHL/indicator/{code}?format=json&per_page=100",
            "observations": observations, "period_start": observations[0]["period"], "period_end": observations[-1]["period"],
        })
    return {"source_id": source["id"], "source": "Banco Mundial", "source_url": source["url"],
            "captured_at": now.isoformat(), "indicators": output}
