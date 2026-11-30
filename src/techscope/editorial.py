"""Quality gate: automatic capture is not editorial approval."""
import re
import unicodedata
from datetime import datetime, timezone, time
from zoneinfo import ZoneInfo

def normalized(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold()) if not unicodedata.combining(c)).split()).strip("()[] .:-")

POSITIVE = ("telecomunicaciones","espectro","radioelectrico","5g","6g","fibra optica","ciberseguridad","inteligencia artificial","datos personales","data center","centro de datos","nube","cloud","plataformas digitales","plataforma digital","conectividad","portabilidad","satelital","roaming","banda ancha","app store","apple","google","microsoft","amazon web services","meta platforms","internet","digitalizacion","digitalizar","soberania digital","identidad digital","entornos digitales","redes sociales","sistemas informaticos","firma electronica","documentos electronicos","servicios digitales","algoritm","bots","sitios web","plataformas en linea","comercializacion digital","interoperabilidad","trazabilidad del gasto electoral digital","aplicaciones tecnologicas","contenido digital","espacios digitales","tecnologias digitales","telecomunicacion","autenticacion multifactor","digital","software","i-med")
NEGATIVE = ("sector forestal","mercado forestal","industria forestal","licencias de conductor","licencia de conductor","ley del transito","pesca artesanal","salmon","acuicultura","logisfashion","fiordo austral","coordinador electrico nacional","homicidio vial","ciclos electricos")
DOMAIN_SOURCES = {"csirt-alerts", "subtel-rss","subtel-consultations","anci-news"}
def is_relevant(record):
    source=record.get("source_id","")
    title=normalized(record.get("title"))
    # Match the actual subject, not the name of a ministry cited in a legal instrument.
    if any(term in title for term in NEGATIVE):return False
    if source=="pisapapeles-rss" or source.startswith(("press-", "guild-")):
        media_terms = ["subtel","telecomunicaciones","espectro radioeléctrico","fibra óptica","redes de telecomunicaciones","portabilidad","conectividad","data center","centro de datos","ciberseguridad","protección de datos","datos personales","regulación digital","ley de inteligencia artificial","fintech","finanzas abiertas","medios de pago","comercio electrónico","plataformas digitales","gobierno digital","licitaciones tecnológicas","contratación tecnológica","neutralidad de red","homologación multibanda","operadores móviles","infraestructura digital","5g privado","internet satelital","compras públicas de tecnología"]
        subject = normalized(f"{record.get('title','')} {record.get('summary','')}")
        return any(normalized(term) in subject for term in media_terms)
    if source in DOMAIN_SOURCES:return True
    if source=="camara-agenda" and record.get("record_type")=="evento" and record.get("commission_id"):return True
    if source in {"camara-open-data","senado-tramitacion","fne-rss","diario-oficial","bcn-leychile","camara-agenda"}:
        title=title.replace("ministerios de transportes y telecomunicaciones","").replace("ministerio de transportes y telecomunicaciones","")
        return any(term in title for term in POSITIVE) or bool(re.search(r"\b(?:claro chile|entel|movistar|wom|telefonica|vtr|starlink)\b", title))
    return True

def rejection(record):
    title = normalized(record.get("title"))
    if record.get("source_id") == "subtel-consultations" and not record.get("attachments"):
        return "legacy_consultation_link"
    if not title or title in {"english version","menu principal","inicio","ver mas","leer mas","clic aqui","aqui","contacto para temas de participacion ciudadana","cuenta publica participativa anual","norma general de participacion ciudadana del mtt"} or re.fullmatch(r"(?:descargar|ver|abrir)(?:\s+(?:el|la))?\s+(?:archivo|comentario|documento|pdf|anexo|respuesta|presentacion)(?:s)?",title):
        return "generic_link_title"
    if not is_relevant(record):
        return "out_of_scope"
    if not str(record.get("url","")).startswith(("https://","http://")):
        return "invalid_source_url"
    return None

def publication_time(record):
    value = record.get("published_at")
    if not value: return None
    try:
        if len(value)==10:
            return datetime.combine(datetime.fromisoformat(value).date(),time(0),ZoneInfo("America/Santiago")).astimezone(timezone.utc)
        t=datetime.fromisoformat(value.replace("Z","+00:00"))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (ValueError,TypeError): return None

def automatic_documentary(record):
    if rejection(record) or not publication_time(record): return False
    source=record.get("source_id")
    title=normalized(record.get("title"))
    from urllib.parse import urlparse
    host=(urlparse(record.get("url","")).hostname or "").lower()
    allowed={"subtel-rss":"subtel.gob.cl","fne-rss":"fne.gob.cl","diario-oficial":"diariooficial.interior.gob.cl","camara-open-data":"camara.cl","anci-news":"anci.gob.cl","bcn-leychile":"leychile.cl","minciencia-news":"minctci.gob.cl","cgr-dictamenes":"contraloria.cl"}
    domain=allowed.get(source)
    if not domain or not (host==domain or host.endswith("."+domain)):return False
    terms=("telecomunic","internet","conectividad","5g","espectro","subtel","digital","ciberseguridad","autenticacion","multifactor","inteligencia artificial","datos personales","apple","plataforma","software","i-med","interoperabilidad","elevenlabs","openai")
    return any(t in title for t in terms) and len(title)>24

def partition(records, approvals):
    indexed, pending = [], []
    for r in records:
        reason = rejection(r)
        approved = bool(r.get("content_hash") and approvals.get(r.get("id")) == r["content_hash"])
        validated = not reason and automatic_documentary(r)
        if reason or not approved and not validated:
            pending.append({"id":r.get("id"),"title":r.get("title"),"url":r.get("url"),"content_hash":r.get("content_hash"),"reason":reason or "editorial_review_required"})
        if not reason:
            indexed.append({**r,"editorial_status":"reviewed" if approved else ("source_validated" if validated else "pending_review")})
    assert all(not rejection(r) for r in indexed)
    return indexed,pending

def weekly_identity(record):
    """Group only explicitly identified laws, never same-title alerts or distinct acts."""
    title=normalized(record.get("title"))
    number=str(record.get("instrument_number") or record.get("norm_number") or "")
    kind=normalized(record.get("instrument_type") or record.get("norm_type"))
    if record.get("record_type")=="norma":
        if kind=="ley" and re.fullmatch(r"\d{2}[. ]?\d{3}",number.strip()):
            return ("law",re.sub(r"\D","",number))
        match=re.match(r"(?:ley\s*(?:numero|n[°ºo.]*)?\s*|ley-)(\d{2}[. ]?\d{3})(?!\d)",title)
        if match:return ("law",re.sub(r"\D","",match.group(1)))
    return ("id",str(record.get("id") or record.get("url") or title))

def unique_weekly(records):
    """Prefer a curated legal synopsis, then a dated original; retain all archive records."""
    grouped={}
    for r in records:
        key=weekly_identity(r)
        if key not in grouped or (r.get("regulatory_item") and not grouped[key].get("regulatory_item")):
            grouped[key]=r
    return sorted(grouped.values(),key=lambda r:str(r.get("published_at") or ""),reverse=True)
