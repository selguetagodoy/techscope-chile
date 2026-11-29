from __future__ import annotations

import json
import math
from datetime import date, datetime

from .common import FetchError, get_url


def _number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result) or result < 0:
        return None
    return int(result) if result.is_integer() else result


def _load_json(body: bytes, label: str) -> dict:
    try:
        value = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FetchError(f"{label}: respuesta JSON inválida: {exc}") from exc
    if not isinstance(value, dict):
        raise FetchError(f"{label}: la respuesta no es un objeto JSON")
    return value


def _fetch_resource(source: dict, state: dict, resource_id: str) -> list[dict] | None:
    page_size = min(1000, max(1, int(source.get("page_size", 1000))))
    max_rows = max(page_size, int(source.get("max_rows", 5000)))
    offset = 0
    total = None
    rows = []
    while total is None or offset < total:
        body, _response = get_url(
            source["datastore_url"],
            state,
            f"{source['id']}:resource:{resource_id}:offset:{offset}",
            params={"resource_id": resource_id, "limit": page_size, "offset": offset},
        )
        if body is None:
            if offset == 0:
                return None
            raise FetchError(f"datos.gob.cl: respuesta condicional incompleta para recurso {resource_id}")
        payload = _load_json(body, f"datos.gob.cl recurso {resource_id}")
        if not payload.get("success"):
            raise FetchError(f"datos.gob.cl no habilitó datastore_search para recurso {resource_id}")
        result = payload.get("result") or {}
        try:
            total = int(result["total"])
        except (KeyError, TypeError, ValueError) as exc:
            raise FetchError(f"datos.gob.cl no informó total para recurso {resource_id}") from exc
        if total > max_rows:
            raise FetchError(f"Recurso {resource_id} supera el máximo configurado de {max_rows} filas")
        page = result.get("records")
        if not isinstance(page, list):
            raise FetchError(f"datos.gob.cl no devolvió filas para recurso {resource_id}")
        rows.extend(page)
        if not page and offset < total:
            raise FetchError(f"datos.gob.cl truncó la página {offset} del recurso {resource_id}")
        offset += len(page)
        if not page:
            break
    return rows


def _indicator(source: dict, package: dict, spec: dict, rows: list[dict], now: datetime) -> list[dict]:
    resource_id = spec["id"]
    date_column = spec.get("date_column", "mes")
    results = []
    for metric in spec.get("metrics", []):
        column = metric["column"]
        observations = {}
        for row in rows:
            raw_period = str(row.get(date_column) or "").strip()[:10]
            try:
                observed_date = date.fromisoformat(raw_period)
            except ValueError:
                continue
            period = observed_date.strftime("%Y-%m")
            value = _number(row.get(column))
            if value is None:
                continue
            if period in observations:
                if observations[period] == value:
                    continue
                raise FetchError(
                    f"datos.gob.cl: valores divergentes dentro del mes {period} en {spec['name']} · {column}"
                )
            observations[period] = value
        if not observations:
            raise FetchError(f"datos.gob.cl: sin observaciones válidas para {spec['name']} · {column}")
        periods = sorted(observations)
        period_end = periods[-1]
        results.append({
            "id": f"sgd-{resource_id[:8]}-{column}",
            "title": metric["title"],
            "unit": metric["unit"],
            "frequency": "mensual",
            "territorial_level": "país",
            "source": "Secretaría de Gobierno Digital",
            "source_url": source["dataset_url"],
            "source_page": source["dataset_url"],
            "source_resource_id": resource_id,
            "resource_name": spec["name"],
            "license": package.get("license_title"),
            "package_modified": package.get("metadata_modified"),
            "period_start": periods[0],
            "period_end": period_end,
            "observations": [{"period": key, "value": observations[key]} for key in periods],
            "note": f"Último período informado por el conjunto: {period_end}.",
        })
    return results


def fetch(source: dict, state: dict, now: datetime, previous: dict | None = None):
    body, _response = get_url(
        source["url"],
        state,
        f"{source['id']}:package",
        params={"id": source["package_id"]},
    )
    if body is None:
        return None
    payload = _load_json(body, "datos.gob.cl package_show")
    if not payload.get("success"):
        raise FetchError("datos.gob.cl no encontró el paquete configurado")
    package = payload.get("result") or {}
    if package.get("name") != source["package_id"]:
        raise FetchError("datos.gob.cl devolvió un paquete distinto al solicitado")
    organization = package.get("organization") or {}
    if organization.get("name") != source["organization"]:
        raise FetchError("datos.gob.cl devolvió una organización distinta a la configurada")

    available = {str(resource.get("id")): resource for resource in package.get("resources", [])}
    previous_by_resource: dict[str, list[dict]] = {}
    for indicator in (previous or {}).get("indicators", []):
        previous_by_resource.setdefault(indicator.get("source_resource_id"), []).append(indicator)

    indicators = []
    for spec in source.get("resources", []):
        resource_id = str(spec.get("id", ""))
        if resource_id not in available:
            raise FetchError(f"El paquete oficial ya no incluye el recurso {resource_id}")
        rows = _fetch_resource(source, state, resource_id)
        if rows is None:
            cached = previous_by_resource.get(resource_id, [])
            if not cached:
                raise FetchError(f"datos.gob.cl no devolvió una copia válida del recurso {resource_id}")
            indicators.extend(cached)
            continue
        indicators.extend(_indicator(source, package, spec, rows, now))

    if not indicators:
        raise FetchError("datos.gob.cl no entregó series mensuales para Gobierno Digital")
    return {
        "source_id": source["id"],
        "source": "Secretaría de Gobierno Digital",
        "source_url": source["dataset_url"],
        "package_id": package["name"],
        "package_title": package.get("title"),
        "package_modified": package.get("metadata_modified"),
        "license": package.get("license_title"),
        "captured_at": now.isoformat(),
        "indicators": indicators,
    }
