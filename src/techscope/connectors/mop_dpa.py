from __future__ import annotations

import json
from datetime import datetime

from .common import FetchError, get_url


def fetch(source: dict, state: dict, now: datetime, previous: dict | None = None):
    url = f"{source['url'].rstrip('/')}/{int(source.get('layer_id', 1))}/query"
    body, _ = get_url(url, state, source["id"], params={
        "where": "1=1", "outFields": "CUT_REG,CUT_PROV,CUT_COM,REGION,PROVINCIA,COMUNA",
        "outSR": 4326, "returnGeometry": "true", "resultRecordCount": 1000, "f": "json",
    }, timeout=(10, 45))
    if body is None:
        return None
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FetchError(f"Respuesta ArcGIS MOP inválida: {exc}") from exc
    if payload.get("error"):
        raise FetchError(f"ArcGIS MOP respondió: {payload['error'].get('message', 'error sin detalle')}")
    features = []
    for item in payload.get("features", []):
        geometry = item.get("geometry") or {}
        rings = geometry.get("rings") or []
        attrs = item.get("attributes") or {}
        if not rings or not attrs.get("CUT_COM"):
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": rings},
            "properties": {
                "cut_reg": str(attrs.get("CUT_REG") or "").zfill(2),
                "cut_prov": str(attrs.get("CUT_PROV") or "").zfill(3),
                "cut_com": str(attrs.get("CUT_COM") or "").zfill(5),
                "region": attrs.get("REGION"), "provincia": attrs.get("PROVINCIA"), "comuna": attrs.get("COMUNA"),
            },
        })
    if not features:
        raise FetchError("El servicio DPA del MOP no devolvió geometrías comunales.")
    return {
        "type": "FeatureCollection", "features": features,
        "metadata": {"source_id": source["id"], "source_url": source["url"], "captured_at": now.isoformat(),
                     "reference_year": 2018, "attribution": "DPA IDE Chile / SUBDERE 2018, MOP; la cartografía derivada requiere revisión de DIFROL."},
    }
