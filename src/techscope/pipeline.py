from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
from urllib.parse import urlsplit
import shutil
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .editorial import partition, publication_time
from .source_health import public_source_status
from .storage import DATA, ROOT, SITE, atomic_json, atomic_text, read_json

LOG = logging.getLogger("techscope")


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_instant(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _source_index(records):
    return {r.get("id"): i for i, r in enumerate(records) if r.get("id")}


def _content_hash(record: dict) -> str:
    ignored = {"first_seen_at", "updated_at", "last_change_at", "last_seen_at", "content_hash", "link_check", "browser_capture_at"}
    content = {k: v for k, v in record.items() if k not in ignored}
    blob = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _migrated_identity(record):
    source = record.get("source_id")
    if source not in {"anci-news", "csirt-alerts", "sernac-noticias"}:
        return None
    url = urlsplit(record.get("url") or "")
    host = (url.hostname or "").lower().removeprefix("www.")
    if host not in {"anci.gob.cl", "csirt.gob.cl", "sernac.cl"} or not url.path:
        return None
    return source, host, url.path.rstrip("/").lower()


def _merge(records: list[dict], incoming: list[dict], captured_at: str):
    ids = _source_index(records)
    identities = {key: i for i,r in enumerate(records) if (key := _migrated_identity(r))}
    created = updated = 0
    for item in incoming:
        if not item or not item.get("id") or not item.get("url") or not item.get("title"):
            continue
        new = dict(item)
        key = _migrated_identity(new)
        index = ids.get(new["id"])
        if index is None and key in identities:
            index = identities[key]
            # Preserve published detail URLs when an official feed changes its ID format.
            new["id"] = records[index]["id"]
        digest = _content_hash(new)
        if index is None:
            new["first_seen_at"] = captured_at
            new["updated_at"] = captured_at
            new["last_change_at"] = captured_at
            new["last_seen_at"] = captured_at
            new["content_hash"] = digest
            records.append(new)
            ids[new["id"]] = len(records) - 1
            if key: identities[key] = len(records) - 1
            created += 1
            continue
        old = records[index]
        first_seen = old.get("first_seen_at", captured_at)
        old_hash = old.get("content_hash") or _content_hash(old)
        new["first_seen_at"] = first_seen
        new["last_seen_at"] = captured_at
        if digest != old_hash:
            new["updated_at"] = captured_at
            new["last_change_at"] = captured_at
            new["content_hash"] = digest
            # Keep the most recent link verification separately from content changes.
            if old.get("link_check"):
                new["link_check"] = old["link_check"]
            records[index] = new
            updated += 1
        else:
            # Refresh normalized fields only when content is semantically unchanged.
            new["updated_at"] = old.get("updated_at", captured_at)
            new["last_change_at"] = old.get("last_change_at", captured_at)
            new["content_hash"] = old_hash
            if old.get("link_check"):
                new["link_check"] = old["link_check"]
            records[index] = new
    records.sort(key=lambda r: (r.get("published_at") or r.get("first_seen_at") or "", r.get("id", "")), reverse=True)
    return created, updated


def reconcile_agenda(records, incoming, source_id, day, captured_at):
    """Preserve history but retire future citations absent from a complete official snapshot."""
    current = {r["id"] for r in incoming if r.get("id")}
    retired = 0
    for r in records:
        if r.get("source_id") != source_id or r.get("record_type") != "evento":
            continue
        if not r.get("event_date") or r["event_date"] < day or r["id"] in current:
            continue
        if r.get("agenda_active") is False:
            continue
        r["agenda_active"] = False
        r["status"] = "No figura en la última agenda temática consultada; no implica cancelación"
        r["agenda_retired_at"] = captured_at
        r["last_change_at"] = captured_at
        r["updated_at"] = captured_at
        r["content_hash"] = _content_hash(r)
        retired += 1
    return retired


def _is_due(source: dict, last_attempt: str | None, now: datetime, force: bool) -> bool:
    if force or not last_attempt:
        return True
    previous = parse_instant(last_attempt)
    if not previous:
        return True
    interval = max(1, int(source.get("frequency_hours", 24)))
    return now - previous >= timedelta(hours=interval)


def _status_template(source: dict, previous: dict | None = None):
    prior = previous or {}
    return {
        "id": source["id"], "name": source["name"], "url": source["url"],
        "priority": source.get("priority", "A"),
        "frequency_hours": source.get("frequency_hours", 24),
        "status": prior.get("status", "not_run"),
        "last_attempt_at": prior.get("last_attempt_at"),
        "last_success_at": prior.get("last_success_at"),
        "items_seen": prior.get("items_seen", 0),
        "rss_diagnostics": prior.get("rss_diagnostics"),
        "items_new": prior.get("items_new", 0),
        "items_updated": prior.get("items_updated", 0),
        "error": prior.get("error"),
        "capture_environment": prior.get("capture_environment"),
        "last_success_environment": prior.get("last_success_environment"),
        "last_success_method": prior.get("last_success_method"),
        "last_browser_capture_at": prior.get("last_browser_capture_at"),
    }


def collect(force: bool = False, only_source=None, exclude_sources=()):
    now = now_utc()
    captured_at = iso(now)
    config = read_json(ROOT / "config/sources.json", {"timezone": "America/Santiago", "sources": []})
    timezone_name = config.get("timezone", "America/Santiago")
    local_now = now.astimezone(ZoneInfo(timezone_name))
    records = read_json(DATA / "records.json", [])
    state = read_json(DATA / "state.json", {"http": {}, "sources": {}, "report_cursors": {}})
    state.setdefault("http", {})
    state.setdefault("sources", {})
    state.setdefault("report_cursors", {})
    source_status = {x.get("id"): x for x in read_json(DATA / "source_status.json", {}).get("sources", [])}
    runs_this_time = 0
    environment = "github_actions" if os.environ.get("GITHUB_ACTIONS") == "true" else "local_manual"

    for source in config.get("sources", []):
        if not source.get("enabled", True):
            continue
        previous = state["sources"].get(source["id"], {})
        row = _status_template(source, source_status.get(source["id"]))
        if (only_source and source["id"] != only_source) or source["id"] in exclude_sources or not _is_due(source, previous.get("last_attempt_at"), now, force):
            source_status[source["id"]] = row
            continue
        runs_this_time += 1
        LOG.info("Consultando %s", source["name"])
        http_before = copy.deepcopy(state["http"])
        try:
            # Keep static-site builds independent of connector dependencies.
            from .connectors import CONNECTORS, DATASET_CONNECTORS
            if source.get("requires_env") and not __import__("os").environ.get(source["requires_env"], "").strip():
                source_run = {
                    "last_attempt_at": captured_at,
                    "capture_environment": environment,
                    "last_success_environment": previous.get("last_success_environment") or row.get("last_success_environment"),
                    "last_success_at": previous.get("last_success_at"),
                    "last_success_method": previous.get("last_success_method") or row.get("last_success_method"),
                    "last_browser_capture_at": previous.get("last_browser_capture_at") or row.get("last_browser_capture_at"),
                    "status": "unconfigured",
                    "items_seen": row.get("items_seen", 0),
                    "items_new": 0,
                    "items_updated": 0,
                    "error": f"Requiere configurar el secreto {source['requires_env']} en GitHub Actions.",
                }
                state["sources"][source["id"]] = source_run
                row.update(source_run)
                source_status[source["id"]] = row
                continue

            method = "institutional_connector"
            browser_at = None
            kind = source.get("kind", "records")
            if kind == "dataset":
                connector = DATASET_CONNECTORS[source["connector"]]
                dataset_path = DATA / "datasets" / f"{source['id']}.json"
                previous_dataset = read_json(dataset_path, None)
                result = connector(source, state, local_now, previous_dataset)
                if result is not None:
                    atomic_json(dataset_path, result)
                elif previous_dataset is None:
                    raise ValueError("La fuente respondió sin una copia previa; no hay conjunto válido que conservar.")
                if isinstance(result, dict):
                    if result.get("type") == "FeatureCollection":
                        item_count = len(result.get("features", []))
                    else:
                        item_count = len(result.get("indicators", result.get("communes", result.get("items", []))))
                else:
                    item_count = row.get("items_seen", 0)
                added = changed = 0
                incoming_count = item_count
            else:
                connector = CONNECTORS[source["connector"]]
                incoming = connector(source, state, local_now, records)
                if not isinstance(incoming, list):
                    raise ValueError("El conector no devolvió una lista de registros.")
                if source["id"] == "senado-agenda":
                    for event in incoming:
                        event["agenda_active"] = True
                    retired = reconcile_agenda(records, incoming, source["id"], local_now.date().isoformat(), captured_at)
                    LOG.info("Senado: %d citas retiradas del calendario vigente", retired)
                browser_times = [r.get("browser_capture_at") for r in incoming if r.get("capture_method") == "browser_visible_text" and r.get("browser_capture_at")]
                if incoming and len(browser_times) == len(incoming):
                    method = "browser_snapshot"
                    browser_at = min(browser_times)
                added, changed = _merge(records, incoming, captured_at)
                incoming_count = len(incoming)
            source_run = {
                "last_attempt_at": captured_at,
                "capture_environment": environment,
                "last_success_environment": environment,
                "last_success_at": browser_at or captured_at,
                "last_success_method": method,
                "last_browser_capture_at": browser_at,
                "status": "ok",
                "items_seen": incoming_count,
                "rss_diagnostics": state.get("rss_diagnostics",{}).get(source["id"]) if source.get("connector")=="rss" else None,
                "items_new": added,
                "items_updated": changed,
                "error": None,
            }
            state["sources"][source["id"]] = source_run
            row.update(source_run)
            LOG.info("%s: %d nuevos, %d actualizados", source["id"], added, changed)
        except Exception as exc:  # A source failure never invalidates other sources or the last good snapshot.
            state["http"] = http_before
            source_run = {
                "last_attempt_at": captured_at,
                "capture_environment": environment,
                "last_success_environment": previous.get("last_success_environment") or row.get("last_success_environment"),
                "last_success_at": previous.get("last_success_at"),
                "last_success_method": previous.get("last_success_method") or row.get("last_success_method"),
                "last_browser_capture_at": previous.get("last_browser_capture_at") or row.get("last_browser_capture_at"),
                "status": "error",
                "items_seen": 0,
                "items_new": 0,
                "items_updated": 0,
                "error": f"{type(exc).__name__}: {str(exc)[:500]}",
            }
            state["sources"][source["id"]] = source_run
            row.update(source_run)
            LOG.exception("Falló el conector %s; se conserva el snapshot previo", source["id"])
        source_status[source["id"]] = row

    configured = [s for s in config.get("sources", []) if s.get("enabled", True)]
    status_rows = []
    for source in configured:
        row = source_status.get(source["id"]) or _status_template(source, state["sources"].get(source["id"]))
        row["url"] = source["url"]
        status_rows.append(row)
    states = [r.get("status") for r in status_rows]
    if not status_rows or all(s == "not_run" for s in states):
        overall = "not_run"
    elif any(s in {"error", "unconfigured"} for s in states):
        overall = "partial"
    elif any(s == "not_run" for s in states):
        overall = "partial"
    else:
        overall = "ok"
    status_doc = {"generated_at": captured_at, "timezone": timezone_name, "overall": overall, "sources": status_rows}
    atomic_json(DATA / "records.json", records)
    atomic_json(DATA / "state.json", state)
    atomic_json(DATA / "source_status.json", status_doc)
    build_site()
    LOG.info("Captura terminada: %d fuentes programadas; estado %s", runs_this_time, overall)
    return status_doc


def build_site():
    """Copy validated datasets and non-secret source metadata into the static site."""
    config = read_json(ROOT / "config/sources.json", {"sources": []})
    timezone_name = config.get("timezone", "America/Santiago")
    taxonomy = read_json(ROOT / "config/taxonomy.json", {"categories": [], "industry_presets": []})
    research = read_json(ROOT / "config/research_sources.json", {"sources": []})
    records = read_json(DATA / "records.json", [])
    status = read_json(DATA / "source_status.json", {"generated_at": None, "timezone": "America/Santiago", "overall": "not_run", "sources": []})
    public_sources = [{k: s.get(k) for k in ("id", "name", "url", "frequency_hours")} for s in config.get("sources", [])]
    # Persistent manually indexed media coverage; live capture takes precedence by URL.
    from .editorial import canonical_url
    existing_urls = {canonical_url(r) for r in records}
    for item in read_json(DATA / "curated/media_seed.json", []):
        url = canonical_url(item)
        if url[0] and url not in existing_urls:
            records.append(item)
            existing_urls.add(url)
    # Manual confirmed agenda suspension, pending the connector refreshing the official citation.
    for r in records:
        if r.get("record_type") == "evento" and r.get("event_date") == "2026-12-03" and r.get("bulletin") == "17795-19":
            r["status"] = "Suspendida"
            r["agenda_active"] = False
    records, pending = partition(records, read_json(DATA / "editorial_approvals.json", {}))
    atomic_json(DATA / "pending.json", pending)
    from .static_pages import slug
    records = [{**r, "detail_url": f"registro/{slug(r)}/"} for r in records]
    atomic_json(SITE / "data/records.json", records)
    search_fields = ("id", "title", "summary", "organization", "published_at", "document_date", "source_id", "record_type", "bulletin", "tags", "url", "detail_url")
    atomic_json(SITE / "data/search-index.json", {"items": [{k: r.get(k) for k in search_fields} for r in records]})
    public_status = public_source_status(status)
    atomic_json(SITE / "data/source_status.json", public_status)
    atomic_json(SITE / "data/sources.json", public_sources)
    atomic_json(SITE / "data/taxonomy.json", taxonomy)
    catalog = []
    status_lookup = {r.get("id"): r for r in status.get("sources", [])}
    for item in research.get("sources", []):
        # Publish a conservative allowlist, not the internal connector design.
        public_item = {k: item.get(k) for k in ("name", "url", "category")}
        configured = [s for s in config.get("sources", []) if s["id"] in item.get("connector_ids", []) and s.get("enabled", True)]
        def current_success(source):
            row = status_lookup.get(source["id"], {})
            last_success = parse_instant(row.get("last_success_at"))
            interval = max(1, int(source.get("frequency_hours", 24)))
            return row.get("status") == "ok" and last_success is not None and now_utc() - last_success <= timedelta(hours=max(2 * interval, 6))
        active = bool(configured) and all(current_success(source) for source in configured)
        public_item["integration_status"] = ("Activa" if active else "Parcial") if configured else "Manual"
        catalog.append(public_item)
    atomic_json(SITE / "data/source-catalog.json", {"captured_design_date": research.get("captured_design_date"), "items": catalog})

    datasets = DATA / "datasets"
    dataset_docs = {}
    for source in config.get("sources", []):
        if source.get("kind") == "dataset":
            dataset_docs[source["id"]] = read_json(datasets / f"{source['id']}.json", None)

    # Keep the existing verified series as a visible initial snapshot until the
    # official connectors have made their first successful capture.
    seed = read_json(DATA / "techscope_estadisticas.json", {})
    facts = seed.get("facts", {}) if isinstance(seed, dict) else {}
    live_indicators = []
    for key in ("subtel-internet-statistics", "subtel-traffic", "world-bank-digital-indicators", "bcch-online", "gobierno-digital-products", "nic-cl-domains"):
        doc = dataset_docs.get(key) or {}
        live_indicators.extend({**item, "captured_at": doc.get("captured_at")} for item in doc.get("indicators", []))
    live_indicators.extend(read_json(DATA / "curated/portabilidad.json", []))
    live_ids = {item.get("id") for item in live_indicators}
    fixed_series = facts.get("fixed_series", [])
    mobile_series = facts.get("mobile_series", [])
    seed_indicators = []
    if fixed_series:
        obs = [{"period": x[0], "value": x[1]} for x in fixed_series if len(x) >= 2]
        seed_indicators.append({"id": "subtel-fixed-internet", "title": "Conexiones de Internet fija", "unit": "conexiones", "frequency": "mensual", "territorial_level": "país", "source": "SUBTEL", "source_url": "https://www.subtel.gob.cl/estudios-y-estadisticas/internet/", "period_start": obs[0]["period"], "period_end": obs[-1]["period"], "observations": obs, "as_of": seed.get("as_of"), "snapshot": True})
    if mobile_series:
        mob_obs = [{"period": x[0], "value": x[1]} for x in mobile_series if len(x) >= 2]
        fiveg_obs = [{"period": x[0], "value": x[2]} for x in mobile_series if len(x) >= 3 and x[2] is not None]
        seed_indicators.append({"id": "subtel-mobile-internet", "title": "Conexiones de Internet móvil", "unit": "conexiones", "frequency": "mensual", "territorial_level": "país", "source": "SUBTEL", "source_url": "https://www.subtel.gob.cl/estudios-y-estadisticas/internet/", "period_start": mob_obs[0]["period"], "period_end": mob_obs[-1]["period"], "observations": mob_obs, "as_of": seed.get("as_of"), "snapshot": True})
        if fiveg_obs:
            seed_indicators.append({"id": "subtel-5g-connections", "title": "Conexiones móviles 5G", "unit": "conexiones", "frequency": "mensual", "territorial_level": "país", "source": "SUBTEL", "source_url": "https://www.subtel.gob.cl/estudios-y-estadisticas/internet/", "period_start": fiveg_obs[0]["period"], "period_end": fiveg_obs[-1]["period"], "observations": fiveg_obs, "as_of": seed.get("as_of"), "snapshot": True})
    live_indicators.extend(item for item in seed_indicators if item["id"] not in live_ids)
    from .subtel_release import merge_release
    live_indicators = merge_release(live_indicators, read_json(DATA / "curated/subtel_release.json", {}))

    # Show large data volumes at a readable decimal scale while retaining the
    # source unit in metadata for traceability and CSV consumers.
    for indicator in live_indicators:
        if str(indicator.get("unit", "")).strip().casefold() != "tb":
            continue
        values = [float(row["value"]) for row in indicator.get("observations", []) if row.get("value") is not None]
        peak = max((abs(value) for value in values), default=0)
        if peak >= 1_000_000:
            divisor, unit = 1_000_000, "EB"
        elif peak >= 1_000:
            divisor, unit = 1_000, "PB"
        else:
            continue
        indicator["source_unit"] = "TB"
        indicator["unit_conversion"] = f"TB decimal → {unit}"
        indicator["unit"] = unit
        for row in indicator.get("observations", []):
            if row.get("value") is not None:
                row["value"] = round(float(row["value"]) / divisor, 4)

    census = dataset_docs.get("censo-2024-internet") or {}
    census_regions = census.get("regions", [])
    census_communes = census.get("communes", [])
    if not census_regions:
        regional_seed = []
        for code, values in facts.get("region_fixed_share", {}).items():
            regional_seed.append({
                "level": "region", "territory_code": str(code).zfill(2),
                "region_code": str(code).zfill(2), "region": values.get("name"),
                "services": {
                    "fixed": {"yes": values.get("fixed_yes"), "total": values.get("households"), "percent": values.get("fixed_pct")},
                    "mobile": {"yes": values.get("mobile_yes"), "total": values.get("households"), "percent": round(100 * values.get("mobile_yes", 0) / values.get("households", 1), 1)},
                    "satellite": {"yes": values.get("satellite_yes"), "total": values.get("households"), "percent": round(100 * values.get("satellite_yes", 0) / values.get("households", 1), 1)},
                }, "snapshot": True,
            })
        census_regions = regional_seed
    stats_doc = {
        "generated_at": iso(now_utc()),
        "coverage": "parcial · instantánea estadística inicial" if seed_indicators and not dataset_docs.get("subtel-internet-statistics") else "según estado por fuente",
        "indicators": live_indicators,
        "territories": {"reference_period": census.get("reference_period", facts.get("census_year", "2024")), "regions": census_regions, "communes": census_communes, "source": census.get("source", "INE · Censo 2024"), "source_url": census.get("source_url", "https://censo2024.ine.gob.cl/"), "snapshot": not bool(census.get("regions")), "as_of": seed.get("as_of") if not census.get("regions") else None, "captured_at": census.get("captured_at")},
    }
    atomic_json(SITE / "data/statistics.json", stats_doc)
    from .series import write_series_svgs
    write_series_svgs(stats_doc["indicators"], SITE / "data/series")
    map_config = read_json(ROOT / "config/map.json", {})
    geojson = dataset_docs.get("mop-dpa") or {"type": "FeatureCollection", "features": [], "metadata": {}}
    geojson = {**geojson, "metadata": {**geojson.get("metadata", {}), **map_config}}
    # Keep the original dataset for provenance. Use a versioned simplified reference for the web.
    compact = read_json(DATA / "static/dpa-2020-simplified.geojson", {})
    original_codes = {str(x.get("properties",{}).get("cut_com")) for x in geojson.get("features",[])}
    simplified_codes = {str(x.get("properties",{}).get("cut_com")) for x in compact.get("features",[])}
    if original_codes and original_codes == simplified_codes and all(x.get("geometry") for x in compact.get("features",[])):
        geojson = {**compact, "metadata":{**geojson.get("metadata",{}),"simplification":"mapshaper 5%, keep-shapes, precision 0.0001; límites referenciales"}}
    atomic_text(SITE / "data/territories.geojson",json.dumps(geojson,ensure_ascii=False,separators=(",",":")))
    topology=read_json(DATA / "static/dpa-2020.topojson",{})
    geometries=[g for obj in topology.get("objects",{}).values() for g in obj.get("geometries",[])]
    topo_codes={str(g.get("properties",{}).get("cut_com")) for g in geometries}
    if original_codes and original_codes==topo_codes and all(g.get("type") in {"Polygon","MultiPolygon"} for g in geometries):
        topology["metadata"]=geojson.get("metadata",{})
        atomic_text(SITE / "data/territories.topojson",json.dumps(topology,ensure_ascii=False,separators=(",",":")))
    else:
        (SITE / "data/territories.topojson").unlink(missing_ok=True)
    procurement_records = [r for r in records if r.get("record_type") == "licitacion"]
    last_purchase_success = next((x.get("last_success_at") for x in status.get("sources",[]) if x.get("id")=="chilecompra-licitaciones"),None)
    for r in procurement_records:
        r["active_at_last_cut"] = bool(last_purchase_success and r.get("last_seen_at")==last_purchase_success and r.get("status")=="Publicada")
        if r.get("status")=="Publicada" and not r["active_at_last_cut"]:r["status"]="Estado por actualizar"
    event_records = [r for r in records if r.get("record_type") in {"evento", "consulta"} and r.get("agenda_active") is not False and (r.get("event_date") or "") >= now_utc().astimezone(ZoneInfo("America/Santiago")).date().isoformat()]
    atomic_json(SITE / "data/purchases.json", {"generated_at": iso(now_utc()), "items": procurement_records[:500]})
    atomic_json(SITE / "data/events.json", {"generated_at": iso(now_utc()), "items": event_records[:500]})
    now = now_utc()
    week_start = now - timedelta(days=7)
    weekly_items = [r for r in records if r.get("editorial_status") in {"reviewed", "source_validated", "attributed_media"} and (published := publication_time(r)) and week_start < published <= now]
    weekly_items.sort(key=lambda r: publication_time(r), reverse=True)
    local_week_start = week_start.astimezone(ZoneInfo(timezone_name)).date()
    local_week_end = now.astimezone(ZoneInfo(timezone_name)).date()
    for item in read_json(DATA / "curated/regulatory_framework.json", []):
        basis = str(item.get("source_date_basis") or "").casefold()
        published = item.get("publication_date")
        if not published or not basis.startswith("publicación en diario oficial"):
            continue
        try:
            publish_day = datetime.fromisoformat(str(published)[:10]).date()
        except ValueError:
            continue
        if local_week_start <= publish_day <= local_week_end:
            weekly_items.append({
                "id": "regulatory-" + str(item.get("id") or published),
                "title": (item.get("id") or item.get("instrument_number") or "Instrumento regulatorio") + " · " + (item.get("title") or ""),
                "summary": item.get("summary"),
                "url": item.get("url"),
                "organization": item.get("authority"),
                "published_at": published,
                "record_type": "norma",
                "source_id": "bcn-leychile",
                "regulatory_item": True,
            })
    from .editorial import ranked_editorial
    weekly_items = ranked_editorial(weekly_items, now)
    status_rows = {row.get("id"): row for row in status.get("sources", [])}
    coverage_errors = []
    for source in config.get("sources", []):
        if not source.get("enabled", True):
            continue
        row = status_rows.get(source["id"], {})
        last_success = parse_instant(row.get("last_success_at"))
        stale_after = timedelta(hours=max(2 * int(source.get("frequency_hours", 24)), 6))
        if row.get("status") in {"error", "unconfigured"}:
            coverage_errors.append(source["name"])
        elif last_success is None or now - last_success > stale_after:
            coverage_errors.append(source["name"])
    coverage = "manual" if not any(s.get("enabled", True) for s in config.get("sources", [])) else ("parcial" if coverage_errors else "activa")
    message = "No hay novedades confirmadas para este período. Consulta el radar y los documentos de origen." if not weekly_items else "Selección de documentos publicados durante los últimos siete días."
    atomic_json(SITE / "data/weekly.json", {
        "generated_at": iso(now), "period_start": iso(week_start), "period_end": iso(now),
        "coverage": coverage, "item_count": len(weekly_items),
        "message": message,
        "items": [{k: r.get(k) for k in ("id", "title", "summary", "url", "organization", "published_at", "last_change_at", "editorial_status", "record_type", "regulatory_item")} for r in weekly_items[:8]],
    })
    if not (SITE / "reportes/index.json").exists():
        atomic_json(SITE / "reportes/index.json", [])
    if not (SITE / "feed.xml").exists():
        atomic_text(SITE / "feed.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>TechScope Chile · Reportes</title><description>Reportes automáticos sobre tecnología, regulación y economía digital de Chile.</description><link>./</link></channel></rss>\n')
    from .static_pages import build_pages
    from .operational import build_operational
    build_operational(records)
    build_pages(records, weekly_items, status, stats_doc)
    from .monthly_events import build_monthly_events
    build_monthly_events()
    from .sectors import build_sectors
    build_sectors(records, stats_doc)
    from .regulatory import build_regulatory
    build_regulatory()
    from .public_signals import build_public_signals
    build_public_signals(records, status)
    from .data_dictionary import build_dictionary
    build_dictionary(SITE, records, stats_doc, status)
    from .navigation import normalize
    from .dashboard import build_dashboard
    build_dashboard(SITE, now)
    from .cgr_regulations import build as build_cgr
    build_cgr()
    normalize()
    from .home_snapshot import build_home
    build_home(SITE, records, now, timezone_name)
    from .api_export import build_api
    build_api(records, status, stats_doc)
    from .public_metadata import finalize_metadata
    finalize_metadata(SITE, records)
    return SITE

