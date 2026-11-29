from __future__ import annotations

from datetime import datetime
from io import BytesIO

from openpyxl import load_workbook

from .common import FetchError, get_url

SERVICE_COLUMNS = {
    "fixed": "internet fija",
    "mobile": "internet movil desde un celular tablet o bam",
    "satellite": "internet por conexion satelital",
}


def _norm(value):
    return " ".join(str(value or "").casefold().replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").split())


def _code(value, width):
    try:
        return str(int(value)).zfill(width)
    except (TypeError, ValueError):
        raw = str(value or "").strip()
        return raw.zfill(width) if raw.isdigit() else raw


def _count(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(str(value).replace(".", "").replace(",", ""))
        except ValueError:
            return 0


def _load_census(body: bytes, source: dict, now: datetime):
    try:
        wb = load_workbook(BytesIO(body), read_only=True, data_only=True)
    except Exception as exc:
        raise FetchError(f"No se pudo leer el XLSX del Censo 2024: {exc}") from exc
    ws = wb["6"] if "6" in wb.sheetnames else next((s for s in wb.worksheets if "6." in s.title and "comuna" in _norm(s.title)), None)
    if ws is None:
        ws = next((s for s in wb.worksheets if "comuna" in _norm(s.title) and "servicio" in _norm(s.title)), None)
    if ws is None:
        raise FetchError("No se encontró la hoja comunal de equipos y servicios del Censo 2024.")
    rows = ws.iter_rows(values_only=True)
    header = None
    indexes = {}
    buckets = {}
    national = {k:{"yes":0,"total":0} for k in SERVICE_COLUMNS}
    for row in rows:
        cells = list(row)
        normalized = [_norm(v) for v in cells]
        if "codigo comuna" in normalized and "internet fija" in normalized:
            header = normalized
            indexes = {
                "region_code": header.index("codigo region"), "region": header.index("region"),
                "province_code": header.index("codigo provincia"), "province": header.index("provincia"),
                "commune_code": header.index("codigo comuna"), "commune": header.index("comuna"),
                "availability": header.index("disponibilidad de equipo o servicio"),
            }
            for key, label in SERVICE_COLUMNS.items():
                idx = next((i for i, name in enumerate(header) if name == label or (key == "mobile" and name.startswith("internet movil desde"))), None)
                if idx is None:
                    raise FetchError(f"No se encontró la columna Censo 2024 requerida: {label}.")
                indexes[key] = idx
            continue
        if header is None or not cells or len(cells) <= max(indexes.values()):
            continue
        region_code = _code(cells[indexes["region_code"]], 2)
        commune_code = _code(cells[indexes["commune_code"]], 5)
        availability = _norm(cells[indexes["availability"]])
        if availability not in {"si", "no", "disponibilidad no declarada"}:
            continue
        if region_code == "00":
            for name in SERVICE_COLUMNS:
                count = _count(cells[indexes[name]])
                national[name]["total"] += count
                if availability == "si":national[name]["yes"] += count
            continue
        if not region_code.isdigit() or not commune_code.isdigit():continue
        level = "commune" if commune_code.isdigit() and int(commune_code) > 0 else "region"
        code = commune_code if level == "commune" else region_code
        key = f"{level}:{code}"
        row_out = buckets.setdefault(key, {
            "level": level, "territory_code": code, "region_code": region_code,
            "region": cells[indexes["region"]], "province_code": _code(cells[indexes["province_code"]], 3),
            "province": cells[indexes["province"]], "commune": cells[indexes["commune"]] if level == "commune" else None,
            "services": {name: {"yes": 0, "total": 0} for name in SERVICE_COLUMNS},
        })
        availability = _norm(cells[indexes["availability"]])
        if availability not in {"si", "no", "disponibilidad no declarada"}:
            continue
        is_yes = availability == "si"
        for name in SERVICE_COLUMNS:
            count = _count(cells[indexes[name]])
            row_out["services"][name]["total"] += count
            if is_yes:
                row_out["services"][name]["yes"] = count
    wb.close()
    rows_out = list(buckets.values())
    regions = [r for r in rows_out if r["level"] == "region"]
    communes = [r for r in rows_out if r["level"] == "commune"]
    if communes and not regions:
        aggregate={}
        for r in communes:
            code=r["region_code"]
            obj=aggregate.setdefault(code,{"level":"region","territory_code":code,"region_code":code,"region":r["region"],"services":{k:{"yes":0,"total":0} for k in SERVICE_COLUMNS}})
            for k in SERVICE_COLUMNS:
                for field in ("yes","total"):obj["services"][k][field]+=r["services"][k][field]
        regions=list(aggregate.values());rows_out+=regions
    if len(communes)!=346 or len(regions)!=16:
        raise FetchError(f"Cobertura censal no coincide con 346 comunas y 16 regiones: {len(communes)}, {len(regions)}")
    for k in SERVICE_COLUMNS:
        for field in ("yes","total"):
            if national[k][field] != sum(r["services"][k][field] for r in communes):
                raise FetchError(f"Reconciliación nacional fallida para {k}/{field}")
    if not communes or not regions:
        raise FetchError(f"La hoja comunal del Censo 2024 produjo {len(regions)} regiones y {len(communes)} comunas; se conserva el último conjunto válido.")
    for row in rows_out:
        for value in row["services"].values():
            value["percent"] = round(100 * value["yes"] / value["total"], 1) if value["total"] else None
    return {
        "source_id": source["id"], "source": "INE · Censo 2024",
        "source_url": source["url"], "captured_at": now.isoformat(), "reference_period": "2024",
        "sheet": ws.title, "definition": "Hogares que declaran el servicio / hogares con respuesta sí, no o no declarada, según cada servicio.",
        "regions": regions, "communes": communes,
    }


def fetch(source: dict, state: dict, now: datetime, previous: dict | None = None):
    body, _ = get_url(source["url"], state, source["id"])
    if body is None:
        return None
    return _load_census(body, source, now)
