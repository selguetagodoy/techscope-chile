"""NIC Chile: stock mensual de nombres de dominio .CL."""
import json,re
from datetime import date
from .common import get_url,FetchError

def parse_series(body,now):
    try:
        doc=json.loads(body)
        if [c.get("label") for c in doc["cols"]] != ["Fecha","Dominios"]:
            raise ValueError("columnas inesperadas")
        obs={}
        for row in doc["rows"]:
            cells=row["c"]
            if len(cells)!=2:raise ValueError("fila inválida")
            match=re.fullmatch(r"Date\((\d{4}),(\d{1,2}),(\d{1,2})\)",cells[0]["v"])
            value=cells[1]["v"]
            if not match or type(value) is not int or value<0:raise ValueError("fecha o valor inválido")
            y,m,d=map(int,match.groups())
            period=date(y,m+1,d)
            if period>now.date() or d!=1:raise ValueError("mes inválido")
            key=period.strftime("%Y-%m")
            if key in obs:raise ValueError("mes duplicado")
            obs[key]=value
        if len(obs)<2:raise ValueError("observaciones insuficientes")
        return [{"period":k,"value":v} for k,v in sorted(obs.items())]
    except (KeyError,TypeError,ValueError,IndexError,AttributeError) as exc:
        raise FetchError(f"NIC Chile: JSON inválido: {exc}") from exc

def fetch(source,state,now,previous=None):
    body,_=get_url(source["url"],state,source["id"])
    if body is None:return None
    obs=parse_series(body,now)
    if previous:
        old=previous.get("indicators",[{}])[0].get("observations",[])
        if old and (len(obs)<len(old) or obs[-1]["period"]<old[-1]["period"]):
            raise FetchError("NIC Chile: serie truncada; se conserva snapshot anterior")
    return {"source_id":source["id"],"captured_at":now.isoformat(),"indicators":[{"id":"nic-cl-domains-stock","title":"Nombres de dominio .CL asignados","unit":"dominios","frequency":"mensual","territorial_level":"país","source":"NIC Chile · estadísticas de nombres de dominio","source_url":source["url"],"source_page":"https://www.nic.cl/estadisticas/crecimiento-detalle.html","period_start":obs[0]["period"],"period_end":obs[-1]["period"],"observations":obs,"note":"Stock mensual publicado por NIC Chile; no equivale a altas, renovaciones ni usuarios únicos."}]}
