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

MEDIA_TERMS = ("subtel","telecomunicaciones","espectro radioelectrico","fibra optica","portabilidad","conectividad","data center","centro de datos","centros de datos","ciberseguridad","ciberataque","proteccion de datos","datos personales","regulacion digital","inteligencia artificial","fintech","finanzas abiertas","medios de pago","comercio electronico","plataformas digitales","gobierno digital","licitaciones tecnologicas","contratacion tecnologica","neutralidad de red","homologacion multibanda","operadores moviles","infraestructura digital","5g privado","internet satelital","compras publicas de tecnologia","derechos digitales","gobernanza de internet","regulacion de plataformas","economia digital","soberania digital","transformacion digital","identidad digital","interoperabilidad","servicios digitales","violencia digital","desinformacion digital","algoritmos","inversion tecnologica","openai","starlink","autenticacion multifactor","telefonia movil","robo de cables","talento digital","evento digital","compras online","5g","algoritmic","seguridad digital","era digital","apple","deep web","datos de acceso","satelites")
MEDIA_DOMAINS = {"pisapapeles-rss":"pisapapeles.net","press-general-ciper":"ciperchile.cl","press-special-dpl":"dplnews.com","press-special-telesemana":"telesemana.com","press-general-chocale":"chocale.cl","press-general-df":"df.cl","press-special-observacom":"observacom.org","guild-derechos-digitales":"derechosdigitales.org"}

MEDIA_DOMAINS.update({"press-general-exante":"ex-ante.cl","guild-acti":"acti.cl","guild-chiledata":"chiledatacenters.com","guild-chiletelcos":"chiletelcos.cl","guild-sofofa":"sofofa.cl","press-special-itsitio":"itsitio.com","press-general-mostrador":"elmostrador.cl","press-general-biobio":"biobiochile.cl","press-general-latercera":"latercera.com","press-general-df-index":"df.cl","press-general-cnn":"cnnchile.com"})

MEDIA_DOMAINS.update({"press-special-veredictum":"veredictum.cl","press-special-revistaei":"revistaei.cl","press-special-energiaestrategica":"energiaestrategica.com"})
def telecom_business(subject):
    return bool(re.search(r"\b(?:millicom|movistar|entel|wom|claro chile)\b",subject) and re.search(r"\b(?:compra|venta|vende|adquisicion|fusion|inversion|accionistas|operacion|presidente|reunion|ceo|redes|telefonia|telecomunicaciones)\b",subject))

def chile_context(record):
    subject=normalized(str(record.get("title") or "")+" "+str(record.get("summary") or ""))
    return bool(re.search(r"\b(chile|chilen[oa]s?|subtel|anci|cplt|sernac|entel|wom|santiago|valparaiso|araucania|tarapaca|antofagasta|atacama|coquimbo|biobio|magallanes|nuble|minciencia|cmf|fne|tdlc|segpres)\b",subject) or (telecom_business(subject) and "kast" in subject))

def attributed_media(record):
    """Accept dated, in-scope captured articles as attributed reporting, not confirmed facts."""
    from urllib.parse import urlparse
    domain=MEDIA_DOMAINS.get(record.get("source_id"))
    host=(urlparse(record.get("url") or "").hostname or "").lower()
    return bool(domain and (host==domain or host.endswith("."+domain))
        and record.get("capture_method")!="manual_source_index"
        and record.get("source_state")=="ok" and record.get("record_type")=="noticia"
        and publication_time(record) and chile_context(record) and not rejection(record))

def editorial_eligible(record):
    return record.get("editorial_status") in {"reviewed","source_validated","attributed_media"} or bool(record.get("regulatory_item"))

def enap_ignis_coverage(record):
    """Recognize this agreement across primary and press headlines, not mixed digests."""
    title = normalized(record.get("title"))
    return all(word in title for word in ("enap", "ignis", "magallanes")) and any(
        word in title for word in ("data center", "centro de datos", "centros de datos")
    )


def editorial_score(record, now):
    """Transparent deterministic ranking; never upgrades source verification."""
    title=normalized(record.get("title"))
    subject=normalized(title+" "+str(record.get("summary") or ""))
    impact=5 if any(k in title for k in ("aprueba","despach","publica ley","ley ","sancion","multa","acus","fallo","vigencia","designa","renuncia")) else 4 if any(k in title for k in ("proyecto","consulta publica","acuerdo","inversion","presupuesto","anuncia","reglamento","resolucion","minister")) else 2
    if record.get("source_id") == "enap-comunicados" and enap_ignis_coverage(record):
        impact=max(4, impact)
    sector=5 if any(k in subject for k in MEDIA_TERMS) else 3
    published=publication_time(record)
    age=max(0,(now-published).total_seconds()/86400) if published else 30
    recency=max(0,5-age/2)
    source=3 if record.get("editorial_status")=="attributed_media" else 5
    novelty=4 if impact>=4 else 2
    return round(6*impact+5*sector+4*recency+3*source+2*novelty,2)

def same_news_event(a,b):
    """Conservative cross-source similarity, retaining all documents in the archive."""
    if a.get("record_type")!="noticia" or b.get("record_type")!="noticia" or a.get("source_id")==b.get("source_id"):return False
    pa,pb=publication_time(a),publication_time(b)
    if not pa or not pb or abs((pa-pb).total_seconds())>172800:return False
    if enap_ignis_coverage(a) and enap_ignis_coverage(b):
        return True
    ta,tb=normalized(a.get("title")),normalized(b.get("title"))
    if not ta or not tb:return False
    na,nb=set(re.findall(r"\d+(?:[.,-]\d+)*",ta)),set(re.findall(r"\d+(?:[.,-]\d+)*",tb))
    if na and nb and na!=nb:return False
    stop={"de","la","el","los","las","en","y","a","por","para","un","una","del","al","que","con","su","se","chile"}
    wa,wb=(set(re.findall(r"[a-z0-9]+",t))-stop for t in (ta,tb))
    if min(len(wa),len(wb))<5:return False
    if any((word in wa)!=(word in wb) for word in ("rechaza","rechazado","aprueba","aprobado","suspende","deroga")):return False
    shared=len(wa&wb)
    return shared>=6 and shared/len(wa|wb)>=0.65 and shared/min(len(wa),len(wb))>=0.85

def canonical_url(record):
    from urllib.parse import urlsplit, parse_qsl, urlencode
    u = urlsplit(record.get("url") or "")
    query = urlencode(sorted((k,v) for k,v in parse_qsl(u.query)
        if not k.lower().startswith("utm_") and k.lower() not in {"fbclid","gclid"}))
    host=u.netloc.lower().removeprefix("www."); path=u.path.rstrip("/")
    if host=="energiaestrategica.com" and path.startswith("/energiaestrategica/es/notes/"):path=path.removeprefix("/energiaestrategica")
    return (host,path,query)


def overlaps(a, b):
    if a.get("id") and a.get("id") == b.get("id"):
        return True
    ka, kb = canonical_url(a), canonical_url(b)
    if ka[0] and ka[1] and ka == kb:
        return True
    ia, ib = weekly_identity(a), weekly_identity(b)
    return (ia[0] == "law" and ia == ib) or same_news_event(a, b)


def exclude_covered(records, covered):
    return [r for r in records if not any(overlaps(r, x) for x in covered)]


def editorial_excerpt(value, limit=360):
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text, text.endswith(("...", "[.]", "[...]", "\u2026"))
    prefix = text[:limit]
    # Prefer a sentence boundary, but avoid discarding most of the excerpt.
    boundaries = list(re.finditer(r"[.!?](?=\s|$)", prefix))
    if boundaries and boundaries[-1].end() >= limit * 0.55:
        return prefix[:boundaries[-1].end()], True
    return prefix.rsplit(" ", 1)[0].rstrip(" ,;:") + "\u2026", True


def ranked_editorial(records, now):
    """Deduplicate exact canonical article URLs and identified laws, preserving archive."""
    unique=unique_weekly(records)
    seen=set()
    out=[]
    # Collapse RSS/index copies of a single article; prefer the earliest known
    # publication date, not the latest time an index happened to capture it.
    by_url = {}
    candidates = []
    for r in unique:
        key = canonical_url(r)
        if r.get("record_type") == "noticia" and key[0] and key[1]:
            old = by_url.get(key)
            if old is None or (publication_time(r) is not None and
                    (publication_time(old) is None or publication_time(r) < publication_time(old))):
                by_url[key] = r
        else:
            candidates.append(r)
    candidates.extend(by_url.values())
    for r in sorted(candidates,key=lambda r:(editorial_score(r,now),str(r.get("published_at") or "")),reverse=True):
        key=canonical_url(r)
        if key in seen and key[0] and key[1]:continue
        seen.add(key)
        duplicate=next((existing for existing in out if same_news_event(existing,r)),None)
        if duplicate is not None:
            duplicate.setdefault("related_coverage",[]).append({"title":r.get("title"),"url":r.get("url"),"organization":r.get("organization")})
            continue
        out.append({**r,"editorial_score":editorial_score(r,now)})
    return out

def is_relevant(record):
    source=record.get("source_id","")
    title=normalized(record.get("title"))
    # Match the actual subject, not the name of a ministry cited in a legal instrument.
    if any(term in title for term in NEGATIVE) and not ("coordinador electrico nacional" in title and any(t in title for t in ("data center","centro de datos","centros de datos","infraestructura digital")) and not any(t in title for t in NEGATIVE if t!="coordinador electrico nacional")):return False
    if source=="pisapapeles-rss" or source.startswith(("press-", "guild-")):
        media_terms = MEDIA_TERMS
        subject = normalized(f"{record.get('title','')} {record.get('summary','')}")
        return any(normalized(term) in subject for term in media_terms) or telecom_business(subject)
    if source in {"camara-votaciones","senado-documentos"}:
        # A digital committee can hear unrelated projects. Validate subject, not committee name.
        subject=title.replace("ministerio de transportes y telecomunicaciones","")
        return any(t in subject for t in POSITIVE) or "apuestas en linea" in subject
    if source in DOMAIN_SOURCES:return True
    if source=="diario-oficial" and record.get("cve") and record.get("gazette_section") and record.get("source_state")=="ok":
        return True  # validated by the gazette connector subject filter and official PDF path
    if source=="camara-agenda" and record.get("record_type")=="evento" and record.get("commission_id"):return True
    if source in {"camara-open-data","senado-tramitacion","fne-rss","diario-oficial","bcn-leychile","camara-agenda"}:
        title=title.replace("ministerios de transportes y telecomunicaciones","").replace("ministerio de transportes y telecomunicaciones","")
        return any(term in title for term in POSITIVE) or bool(re.search(r"\b(?:claro chile|entel|movistar|wom|telefonica|vtr|starlink)\b", title))
    return True

def rejection(record):
    title = normalized(record.get("title"))
    if (record.get("source_id") == "press-special-telesemana"
            and "subtel-autorizo-a-entel-chile-a-cambiar-el-uso-de-50-mhz-de-espectro" in (record.get("url") or "")
            and "us$18.000 millones" in title):
        # SUBTEL states more than CLP 18,000 million, not USD 18 billion.
        return "source_currency_conflict"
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
        if record.get("source_id")=="camara-open-data" and re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00(?:Z|\+00:00)", value):
            value=value[:10]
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
    allowed={"subtel-rss":"subtel.gob.cl","fne-rss":"fne.gob.cl","diario-oficial":"diariooficial.interior.gob.cl","camara-open-data":"camara.cl","anci-news":"anci.gob.cl","bcn-leychile":"leychile.cl","minciencia-news":"minctci.gob.cl","cgr-dictamenes":"contraloria.cl","tdlc-news":"tdlc.cl","cmf-comunicados":"cmfchile.cl","contraloria-noticias":"contraloria.cl","cplt-noticias":"consejotransparencia.cl","cne-prensa":"cne.cl","sernac-noticias":"sernac.cl","segegob-noticias":"msgg.gob.cl","economia-noticias":"economia.gob.cl","hacienda-noticias":"hacienda.cl","gobierno-noticias":"gob.cl","segpres-noticias":"minsegpres.gob.cl","camara-votaciones":"camara.cl","senado-documentos":"senado.cl"}
    allowed.update({"csirt-alerts":"csirt.gob.cl","investchile-blog":"investchile.gob.cl","enap-comunicados":"enap.cl"})
    domain=allowed.get(source)
    if not domain or not (host==domain or host.endswith("."+domain) or (source=="sernac-noticias" and host in {"economia.gob.cl","www.economia.gob.cl"})):return False
    if source=="csirt-alerts":
        return record.get("record_type")=="alerta" and bool(re.search(r"/alertas/[^/]+",record.get("url") or "")) and record.get("source_state")=="ok"
    if source=="enap-comunicados":
        return (record.get("record_type")=="noticia" and record.get("source_state")=="ok"
                and urlparse(record.get("url", "")).path.startswith("/sala-de-prensa/")
                and any(t in title for t in ("data center", "centro de datos", "centros de datos")))
    if source=="investchile-blog":
        return record.get("record_type")=="noticia" and any(t in title for t in ("data center","centro de datos","tecnolog","servicios globales","inteligencia artificial","fintech","software","telecomunic","nube"))
    if source=="senado-documentos":
        if (record.get("capture_method") == "manual_source_index"
                and record.get("record_type") == "noticia"
                and urlparse(record.get("url", "")).path.startswith("/comunicaciones/noticias/")
                and "proteccion de datos personales" in title):
            return True
        return record.get("record_type") in {"indicacion","informe_legislativo"} and bool(record.get("bulletin") and record.get("document_kind") and record.get("official_identifier"))
    if source=="camara-votaciones":return record.get("record_type")=="votacion" and bool(record.get("vote_totals") and record.get("official_identifier") and record.get("bulletin"))
    terms=("telecomunic","internet","conectividad","5g","espectro","subtel","digital","ciberseguridad","autenticacion","multifactor","inteligencia artificial","datos personales","apple","plataforma","software","i-med","interoperabilidad","elevenlabs","openai","medios de pago","tarjetas de pago","finanzas abiertas","fintech","fintec","violencia digital","seguridad de la informacion","economia digital","derechos digitales")
    return any(t in title for t in terms) and len(title)>24

def partition(records, approvals):
    indexed, pending = [], []
    for r in records:
        reason = rejection(r)
        approved = bool(r.get("content_hash") and approvals.get(r.get("id")) == r["content_hash"])
        validated = not reason and automatic_documentary(r)
        media = not reason and attributed_media(r)
        if reason or not approved and not validated and not media:
            pending.append({"id":r.get("id"),"title":r.get("title"),"url":r.get("url"),"content_hash":r.get("content_hash"),"reason":reason or "editorial_review_required"})
        if not reason:
            indexed.append({**r,"editorial_status":"attributed_media" if approved and r.get("source_id","").startswith("press-") else ("reviewed" if approved else ("source_validated" if validated else ("attributed_media" if media else "pending_review")))})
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
