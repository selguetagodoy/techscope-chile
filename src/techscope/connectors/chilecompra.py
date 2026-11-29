"""Authenticated official API; never publish a ticket or request URL containing it."""
import os,json,re
from datetime import timedelta
from .common import FetchError,get_url,make_record
from ..editorial import normalized

STATES={"5":"Publicada","6":"Cerrada","7":"Desierta","8":"Adjudicada","18":"Revocada","19":"Suspendida"}
def fetch(source,state,now,records):
    ticket=os.getenv(source.get("requires_env","CHILECOMPRA_API_TICKET"),"").strip()
    if not ticket:raise FetchError("Integración de Mercado Público pendiente de acceso")
    terms=[normalized(t) for t in source.get("terms",[])]
    def query(params,key):
        try:
            body,_=get_url(source["url"],state,source["id"]+":"+key,params={**params,"ticket":ticket})
            if body is None:return None
            data=json.loads(body)
            listing=data.get("Listado")
            if not isinstance(listing,list):raise ValueError("invalid list")
            return listing
        except Exception as exc:raise FetchError("Mercado Público no entregó una respuesta válida para "+key) from None
    # Official active endpoint plus the latest daily status changes.
    active=query({"estado":"activas"},"active-"+now.date().isoformat())
    recent=query({"fecha":now.strftime("%d%m%Y")},"daily-"+now.date().isoformat())
    if active is None and recent is None:return []
    rows={}
    for item in (recent or [])+(active or []):
        code=str(item.get("CodigoExterno") or "").strip()
        if code:rows[code]=item
    existing={r.get("procurement_code"):r for r in records if r.get("record_type")=="licitacion"}
    out=[];details=0
    for code,item in rows.items():
        title=str(item.get("Nombre") or "").strip()
        if not title:continue
        hay=normalized(title+" "+str(item.get("Descripcion") or ""))
        products=(item.get("Items") or {}).get("Listado") or []
        relevant=code in existing or any(t in hay for t in terms) or any(str(x.get("CodigoCategoria","")).startswith(("43","8111")) for x in products)
        if not relevant:continue
        if details<int(source.get("detail_limit",80)):
            try:
                response=query({"codigo":code},"detail-"+code+"-"+now.date().isoformat())
                if response:
                    item={**item,**response[0]};details+=1
            except FetchError:details+=1
        buyer=item.get("Comprador") or {};dates=item.get("Fechas") or {}
        status=STATES.get(str(item.get("CodigoEstado")),str(item.get("Estado") or "Estado no informado"))
        href="https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion="+code
        old=existing.get(code,{})
        r=make_record(source=source,external_id=code,title=str(item.get("Nombre") or title),url=href,summary=str(item.get("Descripcion") or old.get("summary") or "Licitación registrada en Mercado Público."),published_at=dates.get("FechaPublicacion") or item.get("FechaPublicacion") or old.get("published_at"),organization=buyer.get("NombreOrganismo") or old.get("organization") or "Mercado Público",record_type="licitacion",status=status,extra={"procurement_code":code,"buyer":buyer.get("NombreOrganismo") or old.get("buyer"),"amount":item.get("MontoEstimado") if item.get("MontoEstimado") is not None else old.get("amount"),"currency":item.get("Moneda") or old.get("currency"),"closing_at":dates.get("FechaCierre") or item.get("FechaCierre") or old.get("closing_at"),"awarded_at":dates.get("FechaAdjudicacion"),"territory":buyer.get("RegionUnidad") or old.get("territory"),"commune":buyer.get("ComunaUnidad"),"purchase_type":item.get("Tipo")})
        if r:out.append(r)
    return out
