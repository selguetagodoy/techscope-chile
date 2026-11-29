from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
import unicodedata
from urllib.parse import urljoin

from lxml import html
from openpyxl import load_workbook

from .common import FetchError, get_url

MONTHS = {"ene": 1, "enero": 1, "feb": 2, "febrero": 2, "mar": 3, "marzo": 3,
          "abr": 4, "abril": 4, "may": 5, "mayo": 5, "jun": 6, "junio": 6,
          "jul": 7, "julio": 7, "ago": 8, "agosto": 8, "sep": 9, "septiembre": 9,
          "oct": 10, "octubre": 10, "nov": 11, "noviembre": 11, "dic": 12, "diciembre": 12}


def _norm(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold()) if not unicodedata.combining(c)).split())


def _find_workbook_links(body: bytes, base_url: str):
    doc = html.fromstring(body)
    found = {}
    for anchor in doc.xpath("//a[@href]"):
        label = _norm(" ".join(anchor.itertext()))
        href = anchor.get("href", "")
        if ".xlsx" not in href.casefold():
            continue
        if "conexion" not in label or "internet" not in label:
            continue
        if "fija" in label or "fijas" in label:
            found["fixed"] = urljoin(base_url, href)
        elif "movil" in label or "moviles" in label:
            found["mobile"] = urljoin(base_url, href)
    if not {"fixed", "mobile"}.issubset(found):
        raise FetchError("No se identificaron las dos series XLSX de Internet en el índice oficial SUBTEL.")
    return found


def _number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value) if float(value).is_integer() else float(value)
    raw = str(value).strip().replace(" ", "")
    if not raw:
        return None
    raw = raw.replace(".", "").replace(",", ".") if raw.count(",") == 1 and raw.rfind(",") > raw.rfind(".") else raw.replace(",", "")
    try:
        number = float(raw)
        return int(number) if number.is_integer() else number
    except ValueError:
        return None


def _extract_series(workbook_bytes: bytes, sheet_hint: str, require_5g: bool = False):
    try:
        book = load_workbook(BytesIO(workbook_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise FetchError(f"No se pudo leer el XLSX SUBTEL: {exc}") from exc
    sheet = next((ws for ws in book.worksheets if _norm(sheet_hint) in _norm(ws.title)), None)
    if sheet is None:
        raise FetchError(f"El XLSX SUBTEL no contiene la hoja esperada: {sheet_hint}.")
    rows = sheet.iter_rows(values_only=True)
    observations = {}
    year = None
    total_col = fiveg_col = None
    month_col = year_col = None
    for row in rows:
        cells = list(row)
        normalized = [_norm(v) for v in cells]
        year_header = next((i for i, v in enumerate(normalized) if v == "ano" and i+1 < len(normalized) and normalized[i+1] == "mes"), None)
        if year_header is not None:
            year_col, month_col = year_header, year_header+1
            exact = "total de conexiones moviles" if require_5g else "total de conexiones"
            total_col = next((i for i, v in enumerate(normalized) if v == exact), None)
            fiveg_col = next((i for i, v in enumerate(normalized) if v == "total de conexiones 5g"), None)
            continue
        if total_col is None or month_col is None or len(cells) <= max(total_col, month_col):
            continue
        year_value = _number(cells[year_col])
        if isinstance(year_value, int) and 1900 <= year_value <= 2200:
            year = year_value
        month_value = cells[month_col]
        if isinstance(month_value, (datetime, date)):
            month = month_value.month
            if not year:
                year = month_value.year
        elif isinstance(month_value, (int, float)) and 1 <= int(month_value) <= 12:
            month = int(month_value)
        else:
            month_name = _norm(month_value)
            month = MONTHS.get(month_name)
        if not year or not month:
            continue
        total = _number(cells[total_col])
        if total is None:
            continue
        period = f"{year:04d}-{month:02d}"
        entry = observations.setdefault(period, {"period": period})
        entry["total"] = total
        if require_5g and fiveg_col is not None and len(cells) > fiveg_col:
            entry["5g"] = _number(cells[fiveg_col])
    book.close()
    result = [observations[k] for k in sorted(observations)]
    if not result:
        raise FetchError(f"No se pudo reconocer la serie mensual en la hoja {sheet.title}.")
    if require_5g and not any(x.get("5g") is not None for x in result):
        raise FetchError("La hoja móvil SUBTEL no entregó una columna identificable de conexiones 5G.")
    return result


def _fiber_series(body, sheet_hint):
    book=load_workbook(BytesIO(body),read_only=True,data_only=True)
    ws=next((w for w in book.worksheets if _norm(sheet_hint) in _norm(w.title)),None)
    if ws is None:raise FetchError("Hoja de fibra no disponible")
    year=None;cols=None;out={}
    for row in ws.iter_rows(values_only=True):
        n=[_norm(v) for v in row]
        if "ano" in n and "mes" in n and "conexiones fttx (fibra optica)" in n:
            cols=(n.index("ano"),n.index("mes"),n.index("conexiones fttx (fibra optica)"));continue
        if not cols:continue
        y,m,v=(row[i] if i<len(row) else None for i in cols)
        if isinstance(y,(int,float)) and 1990<=y<=2100:year=int(y)
        month=MONTHS.get(_norm(m)) or (int(m) if isinstance(m,(int,float)) and 1<=m<=12 else None)
        value=_number(v)
        if year and month and value is not None:out[f"{year:04d}-{month:02d}"]=value
    book.close()
    if not out:raise FetchError("No se reconocieron conexiones de fibra")
    return [{"period":k,"value":v} for k,v in sorted(out.items())]


def fetch(source: dict, state: dict, now: datetime, previous: dict | None = None):
    page_body, page_response = get_url(source["url"], state, f"{source['id']}:index-v2")
    if page_body is None:
        return None
    links = _find_workbook_links(page_body, page_response.url)
    previous_indicators = {x.get("id"): x for x in (previous or {}).get("indicators", [])}
    indicators = []
    for key, sheet, identifier, title, unit in (
        ("fixed", "CO_TOT_FIJAS", "subtel-fixed-internet", "Conexiones de Internet fija", "conexiones"),
        ("mobile", "CO_TEC_MOVIL", "subtel-mobile-internet", "Conexiones de Internet móvil", "conexiones"),
    ):
        body, _ = get_url(links[key], state, f"{source['id']}:{key}:v2:{links[key]}")
        if body is None:
            if identifier in previous_indicators:
                indicators.append(previous_indicators[identifier])
                if key == "fixed":
                    indicators.extend(previous_indicators[k] for k in ("subtel-fiber","subtel-residential-fiber") if k in previous_indicators)
                if key == "mobile" and "subtel-5g-connections" in previous_indicators:
                    indicators.append(previous_indicators["subtel-5g-connections"])
                continue
            raise FetchError(f"El XLSX de {key} no está en la caché local y respondió sin contenido nuevo.")
        series = _extract_series(body, sheet, require_5g=(key == "mobile"))
        observations = [{"period": x["period"], "value": x["total"]} for x in series]
        indicators.append({
            "id": identifier, "title": title, "unit": unit, "frequency": "mensual",
            "territorial_level": "país", "source": "SUBTEL",
            "source_url": links[key], "source_page": source["url"],
            "period_start": observations[0]["period"], "period_end": observations[-1]["period"],
            "observations": observations,
        })
        if key == "fixed":
            for sid,hint,name in (("subtel-fiber","CO_TEC_FIJAS","Conexiones fijas de fibra óptica FTTx"),("subtel-residential-fiber","CO_FIJAS_TCL_TECN","Conexiones residenciales de fibra óptica FTTx")):
                obs=_fiber_series(body,hint)
                indicators.append({"id":sid,"title":name,"unit":"conexiones","frequency":"mensual","territorial_level":"país","source":"SUBTEL","source_url":links[key],"source_page":source["url"],"period_start":obs[0]["period"],"period_end":obs[-1]["period"],"observations":obs})
        if key == "mobile":
            fiveg = [{"period": x["period"], "value": x["5g"]} for x in series if x.get("5g") is not None]
            indicators.append({
                "id": "subtel-5g-connections", "title": "Conexiones móviles 5G", "unit": "conexiones",
                "frequency": "mensual", "territorial_level": "país", "source": "SUBTEL",
                "source_url": links[key], "source_page": source["url"],
                "period_start": fiveg[0]["period"], "period_end": fiveg[-1]["period"],
                "observations": fiveg,
            })
    return {"source_id": source["id"], "source": "SUBTEL", "source_url": source["url"],
            "captured_at": now.isoformat(), "indicators": indicators}
