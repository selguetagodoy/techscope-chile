from lxml import html
from .common import get_url,FetchError
from .subtel_statistics import _number
import re
def fetch(source,state,now,previous=None):
    body,res=get_url(source["url"],state,source["id"])
    if body is None:return None
    doc=html.fromstring(body)
    for table in doc.xpath("//table"):
        years=[" ".join(x.text_content().split()) for x in table.xpath(".//thead//th")][2:]
        if len(years)<3 or not all(re.fullmatch(r"20\d{2}",y) for y in years):continue
        for tr in table.xpath(".//tr"):
            if not tr.xpath('.//input[@data-serie="F034.VDCM.INCP.BCCH.2018.SA1.A"]'):continue
            cells=tr.xpath("./td")[2:]
            if len(cells)!=len(years):raise FetchError("Desfase de columnas BDE")
            obs=[]
            for year,cell in zip(years,cells):
                v=_number(cell.text_content().strip())
                if v is not None and 0<=v<=100:obs.append({"period":year,"value":v})
            if len(obs)<3:raise FetchError("Observaciones insuficientes")
            return {"source_id":source["id"],"captured_at":now.isoformat(),"indicators":[{"id":"bcch-online-share","title":"Participación de ventas online en comercio minorista formal","unit":"%","frequency":"anual","territorial_level":"país","source":"Banco Central · estadísticas experimentales IVOCM","source_url":source["url"],"source_page":"https://www.bcentral.cl/web/banco-central/areas/estadisticas/estadisticas-experimentales/ivocm","period_start":obs[0]["period"],"period_end":obs[-1]["period"],"observations":obs,"note":"Estadística experimental, sujeta a revisiones; ventas nominales."}]}
    raise FetchError("No se encontró la serie anual esperada")
