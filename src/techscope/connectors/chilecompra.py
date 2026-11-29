"""ChileCompra connectors: public OCDS access with optional ticketed v1 fallback."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from urllib.parse import quote, unquote, urlsplit

from .common import FetchError, get_url, make_record
from ..editorial import normalized


V1_STATES = {
    "5": "Publicada",
    "6": "Cerrada",
    "7": "Desierta",
    "8": "Adjudicada",
    "18": "Revocada",
    "19": "Suspendida",
}
OCDS_STATES = {
    "active": "Publicada",
    "planned": "Planificada",
    "planning": "Planificada",
    "complete": "Finalizada",
    "cancelled": "Cancelada",
    "unsuccessful": "Desierta",
    "withdrawn": "Retirada",
}

def _deadline_passed(value, now):
    if not value:
        return False
    raw = str(value).strip()
    try:
        if len(raw) == 10:
            end = datetime.fromisoformat(raw).replace(
                hour=23, minute=59, second=59, microsecond=999999,
                tzinfo=getattr(now, "tzinfo", timezone.utc),
            )
        else:
            end = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
        return end.astimezone(timezone.utc) < now.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return False


def _effective_status(status, closing_at, now):
    label = str(status or "Estado no informado")
    if label in {"Publicada", "Planificada"} and _deadline_passed(closing_at, now):
        return "Cierre transcurrido; verificar ficha"
    return label


def _deadline_note(summary):
    note = "El plazo publicado ya transcurrió; confirma en la ficha oficial si hubo prórroga o cambio."
    base = str(summary or "").strip()
    if not base:
        return note
    return (base[:max(0, 700 - len(note) - 1)].rstrip() + " " + note).strip()


def _clean_buyer_name(value):
    parts = [part.strip() for part in str(value or "").split(" | ") if part.strip()]
    if parts and all(normalized(part) == normalized(parts[0]) for part in parts):
        return parts[0]
    return " | ".join(parts) if parts else "Mercado Público"



def _matches_technology(terms, title, description, items=()):
    text_parts = [title or "", description or ""]
    category_codes = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        text_parts.append(item.get("description") or "")
        classification = item.get("classification") or {}
        if isinstance(classification, dict):
            text_parts.extend([classification.get("id") or "", classification.get("description") or ""])
            category_codes.append(str(classification.get("id") or "").replace("-", ""))
    haystack = normalized(" ".join(str(part) for part in text_parts))
    return (
        any(term and term in haystack for term in terms)
        or any(code.startswith(("43", "8111", "8116")) for code in category_codes)
    )


def _ticketed_fetch(source, state, now, records, ticket):
    endpoint = source.get("ticketed_url") or source["url"]
    terms = [normalized(term) for term in source.get("terms", [])]

    def query(params, key):
        try:
            body, _ = get_url(
                endpoint,
                state,
                f"{source['id']}:v1:{key}",
                params={**params, "ticket": ticket},
            )
            if body is None:
                return None
            payload = json.loads(body)
            listing = payload.get("Listado")
            if not isinstance(listing, list):
                raise ValueError("invalid list")
            return listing
        except Exception:
            raise FetchError("Mercado Público v1 no entregó una respuesta válida.") from None

    active = query({"estado": "activas"}, "active-" + now.date().isoformat())
    recent = query({"fecha": now.strftime("%d%m%Y")}, "daily-" + now.date().isoformat())
    if active is None and recent is None:
        return []

    rows = {}
    for item in (recent or []) + (active or []):
        code = str(item.get("CodigoExterno") or "").strip()
        if code:
            rows[code] = item
    existing = {
        str(record.get("procurement_code")): record
        for record in records
        if record.get("source_id") == source["id"] and record.get("record_type") == "licitacion"
    }
    out = []
    details = 0
    detail_limit = int(source.get("ticketed_detail_limit", 80))

    for code, item in rows.items():
        title = str(item.get("Nombre") or "").strip()
        if not title:
            continue
        description = str(item.get("Descripcion") or "")
        products = (item.get("Items") or {}).get("Listado") or []
        relevant = (
            code in existing
            or _matches_technology(terms, title, description)
            or any(str(product.get("CodigoCategoria", "")).startswith(("43", "8111", "8116"))
                   for product in products if isinstance(product, dict))
        )
        if not relevant:
            continue

        if details < detail_limit:
            try:
                detail = query({"codigo": code}, "detail-" + code + "-" + now.strftime("%Y%m%d%H"))
                if detail:
                    item = {**item, **detail[0]}
                details += 1
            except FetchError:
                details += 1

        buyer = item.get("Comprador") or {}
        dates = item.get("Fechas") or {}
        closing_at = dates.get("FechaCierre") or item.get("FechaCierre") or old.get("closing_at")
        status = V1_STATES.get(
            str(item.get("CodigoEstado")),
            str(item.get("Estado") or "Estado no informado"),
        )
        status = _effective_status(status, closing_at, now)
        summary = str(item.get("Descripcion") or old.get("summary") or
                      "Licitación publicada en Mercado Público.")
        if status == "Cierre transcurrido; verificar ficha":
            summary = _deadline_note(summary)
        buyer_name = _clean_buyer_name(
            buyer.get("NombreOrganismo") or old.get("buyer") or old.get("organization")
        )
        href = (
            "https://www.mercadopublico.cl/Procurement/Modules/RFB/"
            "DetailsAcquisition.aspx?idlicitacion=" + code
        )
        old = existing.get(code, {})
        record = make_record(
            source=source,
            external_id=code,
            title=str(item.get("Nombre") or title),
            url=href,
            summary=summary,
            published_at=dates.get("FechaPublicacion") or item.get("FechaPublicacion") or
                         old.get("published_at"),
            organization=buyer_name,
            record_type="licitacion",
            status=status,
            extra={
                "procurement_code": code,
                "buyer": buyer_name,
                "amount": item.get("MontoEstimado") if item.get("MontoEstimado") is not None
                          else old.get("amount"),
                "currency": item.get("Moneda") or old.get("currency"),
                "closing_at": closing_at,
                "awarded_at": dates.get("FechaAdjudicacion"),
                "territory": buyer.get("RegionUnidad") or old.get("territory"),
                "commune": buyer.get("ComunaUnidad"),
                "purchase_type": item.get("Tipo"),
                "data_format": "API Mercado Público v1",
            },
        )
        if record:
            out.append(record)
    return out


def _detail_record(source, code, payload, terms, existing=None, force_relevance=False, now=None):
    if now is None:
        now = datetime.now(timezone.utc)
    releases = payload.get("releases") or []
    releases = [release for release in releases if isinstance(release, dict)]
    if not releases:
        return None
    release = max(releases, key=lambda row: str(row.get("date") or ""))
    tender = release.get("tender") or {}
    if not isinstance(tender, dict):
        return None

    title = str(tender.get("title") or "").strip()
    description = str(tender.get("description") or "").strip()
    items = tender.get("items") or []
    if not isinstance(items, list):
        items = []
    if not title:
        return None
    if not force_relevance and not _matches_technology(terms, title, description, items):
        return None

    entity = tender.get("procuringEntity") or {}
    if not isinstance(entity, dict):
        entity = {}
    parties = release.get("parties") or []
    buyer_party = next(
        (
            party for party in parties
            if isinstance(party, dict) and "buyer" in [str(role).lower() for role in party.get("roles", [])]
        ),
        {},
    )
    buyer = _clean_buyer_name(entity.get("name") or buyer_party.get("name"))
    buyer_address = entity.get("address") or buyer_party.get("address") or {}
    if not isinstance(buyer_address, dict):
        buyer_address = {}

    tender_value = tender.get("value") or {}
    if not isinstance(tender_value, dict):
        tender_value = {}
    awards = [
        award for row in releases for award in (row.get("awards") or [])
        if isinstance(award, dict)
    ]
    award_dates = [str(award.get("date")) for award in awards if award.get("date")]
    tender_period = tender.get("tenderPeriod") or {}
    if not isinstance(tender_period, dict):
        tender_period = {}

    href = (
        "https://www.mercadopublico.cl/Procurement/Modules/RFB/"
        "DetailsAcquisition.aspx?idlicitacion=" + code
    )
    old = existing or {}
    status_raw = str(tender.get("status") or "").strip().lower()
    status = OCDS_STATES.get(status_raw, status_raw.title() if status_raw else "Estado no informado")
    closing_at = tender_period.get("endDate") or old.get("closing_at")
    status = _effective_status(status, closing_at, now)
    item_summary = "; ".join(
        str(item.get("description") or "").strip()
        for item in items[:3]
        if isinstance(item, dict) and item.get("description")
    )
    summary = description or old.get("summary") or item_summary or "Licitación registrada en Mercado Público."
    if status == "Cierre transcurrido; verificar ficha":
        summary = _deadline_note(summary)
    return make_record(
        source=source,
        external_id=code,
        title=title,
        url=href,
        summary=summary,
        published_at=tender_period.get("startDate") or release.get("date") or old.get("published_at"),
        organization=buyer,
        record_type="licitacion",
        status=status,
        extra={
            "procurement_code": code,
            "ocid": release.get("ocid") or old.get("ocid"),
            "ocds_release_at": release.get("date") or old.get("ocds_release_at"),
            "buyer": buyer,
            "amount": tender_value.get("amount") if tender_value.get("amount") is not None
                      else old.get("amount"),
            "currency": tender_value.get("currency") or old.get("currency"),
            "closing_at": closing_at,
            "awarded_at": max(award_dates) if award_dates else old.get("awarded_at"),
            "territory": buyer_address.get("region") or old.get("territory"),
            "commune": buyer_address.get("locality") or old.get("commune"),
            "purchase_type": tender.get("procurementMethodDetails") or
                             release.get("initiationType") or old.get("purchase_type"),
            "data_format": "OCDS público",
        },
    )


def _public_ocds_fetch(source, state, now, records):
    base_url = source["url"].rstrip("/")
    month_key = now.strftime("%Y-%m")
    year, month = now.year, now.month
    window_size = max(50, int(source.get("scan_window", 500)))
    detail_limit = max(1, int(source.get("detail_limit", 120)))
    refresh_limit = max(0, min(detail_limit, int(source.get("refresh_limit", 20))))
    stamp = now.strftime("%Y%m%d%H%M%S")
    terms = [normalized(term) for term in source.get("terms", [])]

    all_months = state.setdefault("chilecompra_ocds", {})
    for key in list(all_months):
        try:
            old_year, old_month = (int(part) for part in key.split("-", 1))
            if old_year * 12 + old_month < year * 12 + month - 1:
                del all_months[key]
        except (TypeError, ValueError):
            del all_months[key]
    month_state = all_months.setdefault(
        month_key, {"total": 0, "seen": [], "pending": [], "refresh_cursor": 0}
    )

    def list_page(start, end, suffix):
        url = f"{base_url}/{year}/{month:02d}/{start}/{end}"
        try:
            body, _ = get_url(
                url,
                state,
                f"{source['id']}:ocds-list:{month_key}:{stamp}:{suffix}",
                timeout=(6, 20),
            )
            if body is None:
                raise ValueError("empty response")
            payload = json.loads(body)
            listing = payload.get("data")
            pagination = payload.get("pagination") or {}
            if not isinstance(listing, list):
                raise ValueError("invalid list")
            total = int(pagination.get("total", len(listing)))
            return listing, max(0, total)
        except Exception:
            raise FetchError("La API pública OCDS de ChileCompra no entregó un listado válido.") from None

    previous_total = int(month_state.get("total") or 0)
    if previous_total <= 0:
        listing, total = list_page(0, 1000, "initial")
        if total > window_size:
            listing, total = list_page(max(0, total - window_size), total, "tail")
        else:
            listing = listing[-window_size:]
    else:
        requested_start = max(0, previous_total - window_size)
        requested_end = max(requested_start + 1, previous_total + window_size)
        listing, total = list_page(requested_start, requested_end, "incremental")
        if total > requested_end:
            listing, total = list_page(max(0, total - window_size), total, "tail")

    month_state["total"] = total
    seen_order = [str(code) for code in month_state.get("seen", []) if code]
    seen = set(seen_order)
    pending = [str(code) for code in month_state.get("pending", []) if code]
    pending_set = set(pending)

    newest_first = []
    for row in reversed(listing):
        if not isinstance(row, dict):
            continue
        tender_url = str(row.get("urlTender") or "")
        code = unquote(urlsplit(tender_url).path.rstrip("/").rsplit("/", 1)[-1])
        if code and code not in seen and code not in pending_set:
            newest_first.append(code)
            pending_set.add(code)
    pending = newest_first + pending

    existing = {
        str(record.get("procurement_code")): record
        for record in records
        if record.get("source_id") == source["id"] and record.get("record_type") == "licitacion"
        and record.get("procurement_code")
    }
    out = []
    attempted = 0
    successful = 0
    failures = 0
    detail_url_template = source.get(
        "detail_url_template",
        "https://api.mercadopublico.cl/APISOCDS/OCDS/tender/{code}",
    )

    def read_detail(code):
        url = detail_url_template.format(code=quote(code, safe="-"))
        body, _ = get_url(
            url,
            state,
            f"{source['id']}:ocds-detail:{month_key}:{stamp}:{code}",
            timeout=(6, 20),
        )
        if body is None:
            raise FetchError("Ficha OCDS sin contenido.")
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise FetchError("Ficha OCDS con formato inválido.")
        return payload

    active_codes = sorted(
        code for code, record in existing.items()
        if record.get("status") in {"Publicada", "Planificada"}
    )
    if active_codes and refresh_limit:
        cursor = int(month_state.get("refresh_cursor") or 0) % len(active_codes)
        rotated = active_codes[cursor:] + active_codes[:cursor]
        refresh_codes = [code for code in rotated if code not in pending_set][:refresh_limit]
        month_state["refresh_cursor"] = (cursor + len(refresh_codes)) % len(active_codes)
        for code in refresh_codes:
            if attempted >= detail_limit:
                break
            attempted += 1
            try:
                detail = read_detail(code)
                successful += 1
                record = _detail_record(
                    source, code, detail, terms, existing=existing.get(code),
                    force_relevance=True, now=now
                )
                if record:
                    out.append(record)
            except Exception:
                failures += 1
                if failures >= 3:
                    break

    while pending and attempted < detail_limit and failures < 3:
        code = pending.pop(0)
        if code in seen:
            continue
        attempted += 1
        try:
            detail = read_detail(code)
            successful += 1
            seen.add(code)
            seen_order.append(code)
            record = _detail_record(
                source, code, detail, terms, existing=existing.get(code),
                force_relevance=code in existing, now=now,
            )
            if record:
                out.append(record)
        except Exception as exc:
            if "HTTP 404" in str(exc):
                seen.add(code)
                seen_order.append(code)
                continue
            pending.insert(0, code)
            failures += 1
            if failures >= 3:
                break

    month_state["pending"] = pending
    month_state["seen"] = seen_order[-max(1000, int(source.get("seen_limit", 10000))):]
    if failures >= 3 and successful == 0 and attempted:
        raise FetchError("La API pública OCDS de ChileCompra no respondió a las fichas.")
    return out


def fetch(source, state, now, records):
    ticket = os.getenv(source.get("requires_env", "CHILECOMPRA_API_TICKET"), "").strip()
    if ticket and source.get("ticketed_url"):
        return _ticketed_fetch(source, state, now, records, ticket)
    return _public_ocds_fetch(source, state, now, records)
