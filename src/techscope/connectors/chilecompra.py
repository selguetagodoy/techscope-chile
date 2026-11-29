from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

from .common import FetchError, get_url, make_record


def fetch(source: dict, state: dict, now: datetime, records: list[dict]) -> list[dict]:
    ticket = os.getenv(source.get("requires_env", "CHILECOMPRA_API_TICKET"), "").strip()
    if not ticket:
        raise FetchError("Configurar el secreto CHILECOMPRA_API_TICKET para consultar Mercado Público.")
    terms = [str(t).casefold() for t in source.get("terms", [])]
    out, seen = [], set()
    for days_ago in range(int(source.get("lookback_days", 2))):
        day = (now.date() - timedelta(days=days_ago)).strftime("%d%m%Y")
        body, _ = get_url(source["url"], state, f"{source['id']}:{day}", params={"fecha": day, "ticket": ticket})
        if body is None:
            continue
        try:
            payload = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise FetchError(f"Respuesta JSON de Mercado Público inválida para {day}.") from exc
        if payload.get("Codigo") and str(payload.get("Codigo")) not in {"0", "1"}:
            raise FetchError(f"Mercado Público: {payload.get('Mensaje', 'respuesta con código de error')}.")
        listing = payload.get("Listado") or []
        if not isinstance(listing, list):
            raise FetchError("Mercado Público no devolvió un arreglo 'Listado'.")
        for item in listing:
            code = str(item.get("CodigoExterno") or "").strip()
            title = str(item.get("Nombre") or "").strip()
            description = str(item.get("Descripcion") or "").strip()
            if not code or not title or code in seen:
                continue
            if terms and not any(term in f"{title} {description}".casefold() for term in terms):
                continue
            seen.add(code)
            buyer = item.get("Comprador") or {}
            unit = item.get("UnidadCompra") or {}
            href = item.get("Link") or f"https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion={code}"
            record = make_record(
                source=source, external_id=code, title=title, url=href,
                summary=description or "Licitación pública registrada en Mercado Público.",
                published_at=item.get("FechaPublicacion") or item.get("FechaCreacion"),
                organization=buyer.get("NombreOrganismo") or source["name"], record_type="licitacion",
                status=item.get("Estado"), extra={
                    "procurement_code": code, "buyer": buyer.get("NombreOrganismo"),
                    "amount": item.get("MontoEstimado"), "currency": item.get("Moneda"),
                    "closing_at": item.get("FechaCierre"), "territory": unit.get("Region"),
                    "commune": unit.get("Comuna"), "purchase_type": item.get("Tipo"),
                    "official_record_url": href,
                },
            )
            if record:
                out.append(record)
    return out
