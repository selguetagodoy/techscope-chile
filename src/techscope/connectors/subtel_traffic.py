"""National monthly traffic, TB; confirm published total against its components."""
from io import BytesIO
from lxml import html
from urllib.parse import urljoin
from openpyxl import load_workbook
from .common import get_url, FetchError
from .subtel_statistics import _norm, _number, MONTHS

def extract(body):
    book=load_workbook(BytesIO(body),read_only=True,data_only=True)
    ws=next((w for w in book.worksheets if w.title.endswith(".TRAF_SENT")),None)
    if ws is None:raise FetchError("No se encontró hoja de tráfico total")
    cols=None;header=None;year=None;out={}
    for row in ws.iter_rows(values_only=True):
        labels=[_norm(v) for v in row]
        if "ano" in labels and "mes" in labels:
            header=(labels.index("ano"),labels.index("mes"));continue
        if header and "total" in labels and any("downlink" in v for v in labels):
            cols=(*header,next(i for i,v in enumerate(labels) if "downlink" in v),next(i for i,v in enumerate(labels) if "uplink" in v),labels.index("total"));continue
        if not cols or len(row)<=max(cols):continue
        y,m,down,up,total=[row[i] for i in cols]
        if isinstance(y,(int,float)) and 1990<=y<=2100:year=int(y)
        month=MONTHS.get(_norm(m))
        if not year or not month:continue
        d,u,t=map(_number,(down,up,total))
        if t is None or d is None or u is None:continue
        if min(d,u,t)<0 or abs(d+u-t)>max(0.01,t*0.000001):raise FetchError("Total de tráfico no conciliado")
        out[f"{year:04d}-{month:02d}"]=round(t,2)
    book.close()
    if len(out)<12:raise FetchError("Serie de tráfico insuficiente")
    return [{"period":k,"value":v} for k,v in sorted(out.items())]

def fetch(source,state,now,previous=None):
    body,res=get_url(source["url"],state,source["id"]+":index")
    if body is None:return None
    found={}
    for a in html.fromstring(body).xpath("//a[@href]"):
        label=_norm(" ".join(a.itertext())); href=a.get("href","")
        if "trafico" not in label or ".xlsx" not in href.lower():continue
        if "movil" in label:found["mobile"]=urljoin(res.url,href)
        elif "fijo" in label:found["fixed"]=urljoin(res.url,href)
    old={i["id"]:i for i in (previous or {}).get("indicators",[])}
    out=[]
    for key,title in (("fixed","Tráfico mensual de Internet fija"),("mobile","Tráfico mensual de Internet móvil")):
        sid="subtel-traffic-"+key
        if key not in found:raise FetchError("No se encontró enlace de tráfico "+key)
        b,_=get_url(found[key],state,source["id"]+":"+key+":"+found[key])
        if b is None and sid in old:out.append(old[sid]);continue
        if b is None:raise FetchError("No hay copia previa de tráfico")
        obs=extract(b)
        out.append({"id":sid,"title":title,"unit":"TB","frequency":"mensual","territorial_level":"país","source":"SUBTEL","source_url":found[key],"source_page":source["url"],"period_start":obs[0]["period"],"period_end":obs[-1]["period"],"observations":obs})
    return {"source_id":source["id"],"captured_at":now.isoformat(),"indicators":out}
