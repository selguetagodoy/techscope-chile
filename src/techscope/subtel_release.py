"""Bridge an official sector report until the monthly workbooks catch up."""
from copy import deepcopy


def merge_release(indicators, release):
    out = deepcopy(indicators)
    if not release:
        return out
    period = release["period"]
    source = release["source_url"]
    for series in out:
        point = release["monthly_points"].get(series.get("id"))
        observations = series.get("observations", [])
        # The XLSX is the authority for periods it already covers. Never fill
        # missing historical months or let an older report replace a new XLSX.
        if not point or not observations or max(row["period"] for row in observations) >= period:
            continue
        series["historical_source_url"] = series["source_url"]
        series["source_url"] = source
        series["period_end"] = period
        series["note"] = (
            "El último dato procede del informe sectorial de SUBTEL. "
            "Los meses intermedios sin planilla pública no se estiman."
        )
        series["observations"].append({
            "period": period, "value": point["value"], "source_url": source,
            "published_date": release["published_date"], "basis": point.get("basis"),
            "source_page_number": point.get("page"),
        })
    for key, label in (("fixed", "fijo"), ("mobile", "móvil")):
        values = release["rolling_traffic_eb"][key]
        periods = sorted(values)
        out.append({
            "id": "subtel-traffic-rolling-" + key,
            "title": "Tráfico de Internet " + label + " · 12 meses acumulados",
            "unit": "EB", "frequency": "acumulado 12 meses", "territorial_level": "país",
            "source": "SUBTEL", "source_url": source,
            "period_start": periods[0], "period_end": periods[-1],
            "note": "Total de los 12 meses terminados en septiembre; no es tráfico mensual.",
            "observations": [{"period": p, "value": values[p], "source_url": source,
                              "source_page_number": 2} for p in periods],
        })
    return out
