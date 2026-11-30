"""Keyword-selected e-SEIA project records from SEA's public ArcGIS layer.
The result is a documented subset of project names, not a complete SEIA export.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .common import FetchError, get_url
from ..editorial import normalized


FIELDS = (
    "ID_EXPEDIENTE,NOMBRE_PROYECTO,FORMA_PRESENTACION,LETRA_TIPOLOGIA,"
    "REGION,TITULAR,ESTADO_EVALUACION,FECHA_PRESENTACION,FECHA_CALIFICACION,"
    "INVERSION_US,URL_EXPEDIENTE,NOMBRE_TIPOLOGIA,COMUNAS"
)
WHERE = (
    "UPPER(NOMBRE_PROYECTO) LIKE '%DATA%CENTER%' "
    "OR UPPER(NOMBRE_PROYECTO) LIKE '%CENTRO%DE%DATOS%' "
    "OR UPPER(NOMBRE_PROYECTO) LIKE '%CENTRO%DATOS%' "
    "OR UPPER(NOMBRE_PROYECTO) LIKE '%CAMPO%DE%DATOS%' "
    "OR UPPER(NOMBRE_PROYECTO) LIKE '%CENTROS%DE%DATOS%'"
)
REGIONS = {
    "RM": "Metropolitana", "I": "Tarapacá", "II": "Antofagasta",
    "III": "Atacama", "IV": "Coquimbo", "V": "Valparaíso",
    "VI": "O'Higgins", "VII": "Maule", "VIII": "Biobío",
    "IX": "La Araucanía", "X": "Los Lagos", "XI": "Aysén",
    "XII": "Magallanes", "XIV": "Los Ríos", "XV": "Arica y Parinacota",
    "XVI": "Ñuble",
}
PAGE_SIZE = 2000


def _project_id(value) -> str:
    if value is None:
        return ""
    try:
        number = float(value)
        return str(int(number)) if number.is_integer() else str(value)
    except (TypeError, ValueError):
        return str(value).strip()


def _day(value) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value) / 1000, tz=timezone.utc).date().isoformat()
        except (OverflowError, OSError, ValueError):
            return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def _official_project_url(value, project_id: str) -> str:
    candidate = str(value or "").strip()
    parts = urlsplit(candidate)
    if parts.scheme == "https" and (parts.hostname or "").lower() == "seia.sea.gob.cl":
        return candidate
    return f"https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente={project_id}"


def _record(feature: dict, layer: int) -> dict | None:
    attrs = feature.get("attributes") if isinstance(feature, dict) else None
    if not isinstance(attrs, dict):
        return None
    title = " ".join(str(attrs.get("NOMBRE_PROYECTO") or "").split())
    compact = normalized(title).replace(" ", "")
    if not title or not any(term in compact for term in ("datacenter", "centrodedatos", "centrodatos", "centrosdedatos", "campodedatos", "camposdedatos")):
        return None
    project_id = _project_id(attrs.get("ID_EXPEDIENTE"))
    if not project_id:
        return None

    presentation = " ".join(str(attrs.get("FORMA_PRESENTACION") or ("EIA" if layer == 1 else "DIA")).split())
    status = " ".join(str(attrs.get("ESTADO_EVALUACION") or "Estado no informado").split())
    qualified = _day(attrs.get("FECHA_CALIFICACION"))
    presented = _day(attrs.get("FECHA_PRESENTACION"))
    day = qualified or presented
    date_basis = "calificación" if qualified else "presentación"
    if not day:
        return None

    region = " ".join(str(attrs.get("REGION") or "").split())
    region = REGIONS.get(region, region)
    commune = " ".join(str(attrs.get("COMUNAS") or "").split())
    owner = " ".join(str(attrs.get("TITULAR") or "Consultar expediente").split())
    typology = " ".join(str(attrs.get("NOMBRE_TIPOLOGIA") or attrs.get("LETRA_TIPOLOGIA") or "").split())
    milestone = f"Estado del expediente: {status} · {presentation}"
    if typology:
        milestone += f" · Tipología: {typology}"
    investment = attrs.get("INVERSION_US")
    try:
        investment = int(round(float(investment))) if investment not in (None, "") else None
    except (TypeError, ValueError, OverflowError):
        investment = None

    return {
        "project_id": project_id,
        "title": title,
        "owner": owner,
        "milestone": milestone,
        "date": day,
        "submitted_at": presented,
        "qualified_at": qualified,
        "region": region,
        "commune": commune,
        "presentation": presentation,
        "status": status,
        "investment_usd": investment,
        "url": _official_project_url(attrs.get("URL_EXPEDIENTE"), project_id),
        "source_url": "https://sig.sea.gob.cl/mapadeproyectos/",
        "date_basis": date_basis,
        "note": (
            f"Registro de la capa pública de proyectos sometidos al SEIA. "
            f"Fecha de {date_basis}; el estado del expediente no acredita operación, "
            "inicio de obras ni vigencia actual."
        ),
    }


def _query_layer(source: dict, state: dict, layer: int, previous_items: list[dict]):
    base = source["url"].rstrip("/")
    expected = "EIA" if layer == 1 else "DIA"
    old = {
        str(item.get("project_id")): item
        for item in previous_items
        if item.get("project_id") and (
            str(item.get("presentation", "")).upper() == expected
            or not item.get("presentation")
        )
    }
    found = {}
    unchanged = False
    offset = 0
    for page in range(100):
        url = f"{base}/{layer}/query"
        key = f"{source['id']}:layer:{layer}:offset:{offset}"
        params = {
            "where": WHERE,
            "outFields": FIELDS,
            "returnGeometry": "false",
            "resultRecordCount": PAGE_SIZE,
            "resultOffset": offset,
            "f": "json",
        }
        body, response = get_url(url, state, key, params=params)
        if body is None:
            if getattr(response, "status_code", None) == 304:
                unchanged = True
                break
            raise FetchError(f"SEA e-SEIA: respuesta vacía en capa {expected}.")
        try:
            payload = json.loads(body)
        except (TypeError, json.JSONDecodeError) as exc:
            raise FetchError(f"SEA e-SEIA: JSON inválido en capa {expected}.") from exc
        if isinstance(payload, dict) and payload.get("error"):
            error = payload["error"]
            raise FetchError(f"SEA e-SEIA: ArcGIS rechazó capa {expected} ({error.get('code', 'sin código')}).")
        features = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(features, list):
            raise FetchError(f"SEA e-SEIA: estructura inesperada en capa {expected}.")
        for feature in features:
            record = _record(feature, layer)
            if record:
                found[record["project_id"]] = record
        if not payload.get("exceededTransferLimit") and len(features) < PAGE_SIZE:
            break
        if not features:
            break
        offset += len(features)
    if unchanged:
        found = {**old, **found}
    return found


def fetch(source: dict, state: dict, now: datetime, previous: dict | None = None) -> dict:
    previous_items = (previous or {}).get("items", [])
    items = {}
    errors = []
    for layer in (1, 2):
        try:
            items.update(_query_layer(source, state, layer, previous_items))
        except FetchError as exc:
            errors.append(str(exc))
    if errors:
        raise FetchError(" · ".join(errors)[:500])
    ordered = sorted(items.values(), key=lambda item: (item.get("date") or "", item.get("project_id") or ""), reverse=True)
    return {
        "source_id": source["id"],
        "captured_at": now.isoformat(),
        "source_url": source["url"],
        "item_count": len(ordered),
        "items": ordered,
        "note": (
            "Búsqueda por nombre en el servicio público ProyectosSEIA (capas EIA y DIA). "
            "Selección de proyectos de data centers; no es un catastro exhaustivo. Conserva por separado presentación y calificación."
        ),
    }
