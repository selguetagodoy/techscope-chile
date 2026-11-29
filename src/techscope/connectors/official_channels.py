"""Fallback between documented official channels; preserve source identity."""
from .common import FetchError
from . import rss, anci, csirt_alerts, official_dated

def fetch(source,state,now,records):
    alternatives=source.get("official_alternatives",[])
    errors=[]
    connectors={"rss":rss.fetch,"anci":anci.fetch,"csirt_alerts":csirt_alerts.fetch,"official_dated":official_dated.fetch}
    for spec in alternatives:
        current={**source,**spec}
        method=spec["connector"]
        if method not in connectors:
            raise FetchError("Conector alternativo no reconocido")
        # Isolate conditional validators by channel, while keeping document IDs stable.
        channel_state=state.setdefault("official_channel_state",{}).setdefault(source["id"]+":"+spec["url"],{})
        try:
            rows=connectors[method](current,channel_state,now,records)
        except FetchError as exc:
            errors.append(f"{method}: {str(exc)}")
            continue
        for row in rows:
            row.setdefault("capture_method","official_"+method)
            row["retrieved_from"]=spec["url"]
        return rows
    raise FetchError("Canales oficiales no disponibles: "+" | ".join(errors))
