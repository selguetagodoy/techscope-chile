"""SEA monthly COEVA results, not an exhaustive project registry."""
from datetime import date,datetime
from decimal import Decimal,InvalidOperation
from urllib.parse import urljoin,urlsplit,parse_qs
import re
from lxml import html
from .common import FetchError,get_url
from ..editorial import normalized

def txt(n):return " ".join(" ".join(n.itertext()).split())
def is_dc(t):return bool(re.search(r"\b(?:data\s*centers?|centros? de datos)\b",normalized(t)))
def grid(table):
    """Expand HTML row/column spans into a rectangular sequence of rows."""
    pending={}
    for tr in table.xpath(".//tr"):
        cells={}
        next_pending={}
        col=0
        for node in tr.xpath("./th|./td"):
            while col in pending:
                prior,remaining=pending[col]
                cells[col]=prior
                if remaining>1:next_pending[col]=(prior,remaining-1)
                col+=1
            colspan=max(1,int(node.get("colspan","1")))
            rowspan=max(1,int(node.get("rowspan","1")))
            for offset in range(colspan):
                cells[col+offset]=node
                if rowspan>1:next_pending[col+offset]=(node,rowspan-1)
            col+=colspan
        for idx,(prior,remaining) in pending.items():
            if idx not in cells:
                cells[idx]=prior
                if remaining>1:next_pending[idx]=(prior,remaining-1)
        pending=next_pending
        if cells:yield [cells.get(k) for k in range(max(cells)+1)]

def parse_report(body,url,now):
    parser=html.HTMLParser(encoding="utf-8")
    doc=html.fromstring(body,parser=parser)
    valid=0;output=[]
    for table in doc.xpath("//table"):
        cols=None
        for row in grid(table):
            text=[txt(n) if n is not None else "" for n in row]
            keys=[normalized(t) for t in text]
            if cols is None:
                def find(pred):return next((i for i,k in enumerate(keys) if pred(k)),None)
                c={"region":find(lambda k:"regional" in k or k=="region"),"title":find(lambda k:k in ("proyecto","nombre proyecto","nombre del proyecto")),"type":find(lambda k:"dia/eia" in k or "via ingreso" in k or "via de ingreso" in k),"amount":find(lambda k:"inversion" in k or k=="mmu"),"date":find(lambda k:"fecha" in k and ("coeva" in k or "comision" in k)),"result":find(lambda k:"resultado" in k)}
                if all(v is not None for v in c.values()):cols=c
                continue
            if len(row)<=max(cols.values()):continue
            values={k:text[i] for k,i in cols.items()}
            try:
                day=datetime.strptime(values["date"],"%d-%m-%Y").date()
            except ValueError:
                try:day=datetime.strptime(values["date"],"%d/%m/%Y").date()
                except ValueError:continue
            if day>now.date() or normalized(values["result"]) not in {"aprobado","rechazado","condicionado","favorable","desfavorable"}:continue
            valid+=1
            if not is_dc(values["title"]):continue
            href=next((urljoin(url,a.get("href")) for n in row if n is not None for a in n.xpath(".//a[@href]") if urlsplit(urljoin(url,a.get("href"))).hostname=="seia.sea.gob.cl" and parse_qs(urlsplit(urljoin(url,a.get("href"))).query).get("id_expediente")),None)
            if not href:continue
            pid=parse_qs(urlsplit(href).query)["id_expediente"][0]
            if not pid.isdigit():continue
            amount=None
            raw=re.sub(r"[^0-9,.]","",values["amount"])
            try:
                if raw:
                    n=Decimal(raw.replace(".","").replace(",","."))
                    if n>=0:amount=int(n*1000000)
            except InvalidOperation:pass
            output.append({"project_id":pid,"title":values["title"],"owner":"Consultar expediente","region":values["region"],"milestone":"Calificación ambiental: "+values["result"]+" · "+values["type"],"date":day.isoformat(),"investment_usd":amount,"url":href,"source_url":url,"note":"Resultado e inversión declarada en tabla oficial SEA. No acredita operación ni vigencia actual."})
    if not valid:raise FetchError("SEA: no se reconoció una tabla de calificación válida")
    return output

def fetch(source,state,now,previous=None):
    old=(previous or {}).get("items",[])
    results={(x["project_id"],x["date"]):x for x in old}
    urls=list(source.get("seed_urls",[])) if not old else []
    errors=[];ok=0
    try:
        body,response=get_url(source["url"],state,source["id"]+":index")
        if body:
            doc=html.fromstring(body)
            for a in doc.xpath("//a[@href]"):
                u=urljoin(response.url,a.get("href"))
                t=normalized(txt(a))
                if urlsplit(u).hostname=="www.sea.gob.cl" and "/noticias/" in u and ("calificaron" in t or ("aprobaron" in t and "ambientalmente" in t)):
                    if u not in urls:urls.append(u)
        elif previous:ok+=1
    except FetchError as exc:errors.append(str(exc))
    for url in urls[:source.get("max_reports",6)]:
        try:
            body,_=get_url(url,state,source["id"]+":"+url)
            if body is None:ok+=1;continue
            for item in parse_report(body,url,now):
                results[(item["project_id"],item["date"])]=item
            ok+=1
        except (FetchError,ValueError) as exc:errors.append(str(exc))
    if not ok:raise FetchError("SEA: ninguna tabla validada; "+("; ".join(errors))[:300])
    if errors:raise FetchError("SEA: cobertura parcial de tablas; se conserva snapshot anterior. "+("; ".join(errors))[:300])
    return {"source_id":source["id"],"captured_at":now.isoformat(),"items":sorted(results.values(),key=lambda x:(x["date"],x["project_id"]),reverse=True),"note":"Selección de calificaciones detectadas en tablas mensuales oficiales; no exhaustiva."}
