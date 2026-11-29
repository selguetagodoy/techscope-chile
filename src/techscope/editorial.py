"""Quality gate: automatic capture is not editorial approval."""
import re
import unicodedata
from datetime import datetime, timezone, time
from zoneinfo import ZoneInfo

def normalized(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold()) if not unicodedata.combining(c)).split()).strip("()[] .:-")

def rejection(record):
    title = normalized(record.get("title"))
    if record.get("source_id") == "subtel-consultations" and not record.get("attachments"):
        return "legacy_consultation_link"
    if not title or title in {"english version","menu principal","inicio","ver mas","leer mas","clic aqui","aqui","contacto para temas de participacion ciudadana","cuenta publica participativa anual","norma general de participacion ciudadana del mtt"} or re.fullmatch(r"(?:descargar|ver|abrir)(?:\s+(?:el|la))?\s+(?:archivo|comentario|documento|pdf|anexo|respuesta|presentacion)(?:s)?",title):
        return "generic_link_title"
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
    allowed={"subtel-rss":"subtel.gob.cl","fne-rss":"fne.gob.cl","diario-oficial":"diariooficial.interior.gob.cl","camara-open-data":"camara.cl","anci-news":"anci.gob.cl","bcn-leychile":"leychile.cl"}
    domain=allowed.get(source)
    if not domain or not (host==domain or host.endswith("."+domain)):return False
    terms=("telecomunic","internet","conectividad","5g","espectro","subtel","digital","ciberseguridad","autenticacion","multifactor","inteligencia artificial","datos personales","apple","plataforma","software","licencia de conductor","licencias de conductor","i-med","interoperabilidad")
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
