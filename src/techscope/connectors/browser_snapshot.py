"""Import recent, browser-visible text captures from versioned JSON files."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .common import FetchError, make_record
from ..storage import ROOT


def _instant(value):
    if not isinstance(value, str) or not value.strip():
        raise FetchError("La captura no incluye captured_at ISO 8601.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise FetchError("captured_at no es una fecha ISO 8601 válida.") from exc
    if parsed.tzinfo is None:
        raise FetchError("captured_at debe incluir zona horaria.")
    return parsed.astimezone(timezone.utc)


def _official_url(value, allowed_hosts, field_name):
    if not isinstance(value, str) or not value.strip():
        raise FetchError(f"{field_name} no contiene una URL.")
    parts = urlsplit(value.strip())
    host = (parts.hostname or "").lower()
    allowed = [str(x).lower().lstrip(".") for x in allowed_hosts]
    if parts.scheme != "https" or parts.username or parts.password or not host or not any(host == item or host.endswith("." + item) for item in allowed):
        raise FetchError(f"{field_name} debe ser HTTPS y pertenecer a un dominio oficial permitido.")
    return value.strip()


def _capture_path(source):
    raw = str(source.get("browser_capture_path") or "").strip()
    if not raw:
        raise FetchError("La fuente no configura browser_capture_path.")
    path = (ROOT / raw).resolve()
    if not path.is_relative_to(ROOT.resolve()):
        raise FetchError("browser_capture_path sale del repositorio.")
    return path


def _read_snapshot(source, now):
    path = _capture_path(source)
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FetchError(f"No existe la captura JSON {path.relative_to(ROOT)}.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise FetchError("No se pudo leer la captura JSON de navegador.") from exc
    if not isinstance(snapshot, dict) or snapshot.get("schema_version") != 1:
        raise FetchError("La captura JSON debe usar schema_version 1.")
    if snapshot.get("source_id") != source.get("id"):
        raise FetchError("source_id de la captura no coincide con la fuente configurada.")
    if snapshot.get("extraction") != "visible_text":
        raise FetchError("La captura debe declarar extraction=visible_text.")
    allowed_hosts = source.get("browser_allowed_hosts", [])
    source_url = _official_url(snapshot.get("source_url"), allowed_hosts, "source_url")
    captured_at = _instant(snapshot.get("captured_at"))
    now_utc = now.astimezone(timezone.utc)
    if captured_at > now_utc + timedelta(minutes=5):
        raise FetchError("captured_at está más de cinco minutos en el futuro.")
    max_age = max(1, int(source.get("browser_capture_max_age_hours", 24)))
    if now_utc - captured_at > timedelta(hours=max_age):
        raise FetchError(f"La captura venció; máximo permitido: {max_age} horas.")
    records = snapshot.get("records")
    if not isinstance(records, list) or not records:
        raise FetchError("La captura no contiene registros.")
    return snapshot, source_url, captured_at, records, allowed_hosts


def _publication_after_capture(value, captured_at):
    from zoneinfo import ZoneInfo
    from .common import parse_date
    if len(str(value)) == 10:
        try:
            return date.fromisoformat(value) > captured_at.astimezone(ZoneInfo("America/Santiago")).date()
        except ValueError as exc:
            raise FetchError("Fecha de publicación inválida.") from exc
    normalized = parse_date(value)
    if not normalized:
        raise FetchError("Fecha de publicación inválida.")
    return _instant(normalized) > captured_at + timedelta(minutes=5)


def _records(source, now):
    snapshot, source_url, captured_at, items, allowed_hosts = _read_snapshot(source, now)
    captured_iso = captured_at.isoformat(timespec="seconds").replace("+00:00", "Z")
    output = {}
    today = now.date()
    last_day = today + timedelta(days=max(1, int(source.get("window_days", 30))))
    allowed_types = {"noticia", "documento", "norma", "consulta", "evento"}
    for item in items:
        if not isinstance(item, dict):
            continue
        title = " ".join(str(item.get("title") or "").split())
        if not title:
            continue
        url = _official_url(item.get("url"), allowed_hosts, "record.url")
        record_type = str(item.get("record_type") or source.get("record_type", ["documento"])[0])
        if record_type not in allowed_types:
            raise FetchError(f"record_type no permitido en captura: {record_type}.")
        external_id = str(item.get("external_id") or url).strip()
        published_at = item.get("published_at")
        event_date = item.get("event_date")
        if record_type == "evento":
            try:
                parsed_day = date.fromisoformat(str(event_date))
            except ValueError as exc:
                raise FetchError(f"Evento sin event_date válido: {title[:100]}.") from exc
            if parsed_day < today or parsed_day > last_day:
                continue
            # A meeting date is not the date the citation was published.
            if not item.get("published_at_text"):
                published_at = None
        if published_at and _publication_after_capture(published_at, captured_at):
            raise FetchError("La fecha de publicación es posterior a la captura.")
        summary = " ".join(str(item.get("summary") or "").split())
        extra = {
            key: item[key]
            for key in (
                "published_at_text", "event_date", "start_time", "end_time", "commission",
                "venue", "event_type", "citation", "invited", "bulletin", "week_id",
            )
            if key in item
        }
        extra.update({
            "capture_method": "browser_visible_text",
            "browser_capture_at": captured_iso,
            "retrieved_from": source_url,
        })
        record = make_record(
            source=source,
            external_id=external_id,
            title=title,
            url=url,
            summary=summary,
            published_at=published_at,
            organization=item.get("organization") or source.get("name"),
            record_type=record_type,
            status=item.get("status") or ("Citada" if record_type == "evento" else "publicación institucional"),
            extra=extra,
        )
        if record:
            output[record["id"]] = record
    if not output:
        raise FetchError("No quedaron registros vigentes y válidos en la captura.")
    return list(output.values())


def fetch(source, state, now, records):
    try:
        return _records(source, now)
    except FetchError as capture_error:
        fallback_name = source.get("browser_fallback_connector")
        if not fallback_name:
            raise
        try:
            if fallback_name == "official_channels":
                from .official_channels import fetch as live_fetch
            elif fallback_name == "camara_sessions":
                from .camara_sessions import fetch as live_fetch
            else:
                raise FetchError("El conector alternativo configurado no está permitido.")
            fallback_source = dict(source)
            if source.get("live_fallback_url"):
                fallback_source["url"] = source["live_fallback_url"]
            return live_fetch(fallback_source, state, now, records)
        except FetchError as live_error:
            raise FetchError(
                f"Captura de navegador no utilizable ({capture_error}); "
                f"conector automático alternativo también falló ({live_error})"
            ) from live_error
