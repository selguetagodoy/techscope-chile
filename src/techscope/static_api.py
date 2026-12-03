"""Publish a small, source-preserving, read-only API on GitHub Pages."""

from __future__ import annotations

import html
import gzip
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

PAGE_SIZE = 250
SCHEMA_VERSION = "1.0.0"
FIELDS = ("title", "summary", "date", "organization", "record_type", "status",
          "verification_status", "source_updated_at", "source_kind")


def _write(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def _https(value):
    value = str(value or "").strip()
    parsed = urlsplit(value)
    return value if parsed.scheme == "https" and parsed.hostname else None


def make_item(row, *, key=None, title=None, date=None, organization=None,
              source=None, detail=None, fields=()):
    """Keep only documented fields and an actual source link; never invent a citation."""
    if not isinstance(row, dict):
        return None
    source_url = _https(row.get(source)) if source else None
    source_url = source_url or _https(row.get("url")) or _https(row.get("source_url"))
    identifier = row.get(key) if key else row.get("id")
    if identifier is None or not source_url:
        return None
    item = {"id": str(identifier), "title": str(row.get(title or "title") or row.get("name") or "").strip(),
            "source_url": source_url}
    if not item["title"]:
        return None
    for field in FIELDS:
        if field in row and row[field] not in (None, "") and field not in item:
            item[field] = row[field]
    if date and row.get(date):
        item["date"] = row[date]
    if organization and row.get(organization):
        item["organization"] = row[organization]
    if row.get("checked_at") or row.get("verified_on"):
        item["source_updated_at"] = row.get("checked_at") or row.get("verified_on")
    if detail:
        link = detail(row)
        if _https(link):
            item["observatory_url"] = link
    item["attributes"] = {field: row[field] for field in fields if field in row and row[field] not in (None, "")}
    if not item["attributes"]:
        del item["attributes"]
    return item


def publish(site: Path, base: str, name: str, generated_at: str, collections: dict):
    """collections: slug -> {items, source, updated, scope, limitations}."""
    api = site / "api/v1"
    manifest = {"schema_version": SCHEMA_VERSION, "name": name, "generated_at": generated_at,
                "geography": "Chile", "base_url": base + "api/v1/",
                "search_index": base + "api/v1/search-index.json",
                "search_index_gzip": base + "api/v1/search-index.json.gz", "collections": {}}
    search_index = []
    for slug, spec in collections.items():
        if not re.fullmatch(r"[a-z][a-z0-9-]*", slug):
            raise ValueError(f"Invalid collection name: {slug}")
        items = spec["items"]
        if not items:
            continue
        ids = [item["id"] for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate IDs in {slug}")
        metadata = {"schema_version": SCHEMA_VERSION, "generated_at": generated_at,
                    "source_updated_at": spec.get("updated"), "record_count": len(items),
                    "geography": "Chile", "scope": spec["scope"],
                    "limitations": spec["limitations"], "source": spec["source"],
                    "reuse": "Check the terms of each original source; this compilation grants no rights over third-party material."}
        paths = []
        if len(items) > PAGE_SIZE:
            for i in range(0, len(items), PAGE_SIZE):
                path = f"{slug}/page-{i // PAGE_SIZE + 1:03d}.json"
                paths.append(path)
                _write(api / path, {**metadata, "page": i // PAGE_SIZE + 1,
                                    "items": items[i:i + PAGE_SIZE],
                                    "next": base + "api/v1/" + f"{slug}/page-{i // PAGE_SIZE + 2:03d}.json" if i + PAGE_SIZE < len(items) else None})
        _write(api / f"{slug}.json", {**metadata, "items": items[:PAGE_SIZE],
                                       **({"pages": [base + "api/v1/" + p for p in paths],
                                           "next": base + "api/v1/" + paths[1] if len(paths) > 1 else None}
                                          if paths else {})})
        for i, item in enumerate(items):
            entry = {key: item[key] for key in ("id", "title", "summary", "date", "organization", "status", "source_updated_at",
                                                 "verification_status", "source_url", "observatory_url") if item.get(key)}
            entry["collection"] = slug
            entry["page_url"] = base + "api/v1/" + (paths[i // PAGE_SIZE] if paths else slug + ".json")
            search_index.append(entry)
        manifest["collections"][slug] = {"url": base + f"api/v1/{slug}.json",
                                         "record_count": len(items), "page_count": len(paths) or 1,
                                         "scope": spec["scope"]}
    _write(api / "search-index.json", {"schema_version": SCHEMA_VERSION, "generated_at": generated_at,
                                       "record_count": len(search_index), "items": search_index})
    (api / "search-index.json.gz").write_bytes(gzip.compress((api / "search-index.json").read_bytes(), compresslevel=9, mtime=0))
    _write(api / "manifest.json", manifest)
    _write(api / "record.schema.json", {
        "$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Observatory record",
        "type": "object", "required": ["id", "title", "source_url"],
        "properties": {"id": {"type": "string"}, "title": {"type": "string"},
                       "source_url": {"type": "string", "format": "uri", "pattern": "^https://"},
                       "observatory_url": {"type": "string", "format": "uri"},
                       "date": {"type": "string"}, "organization": {"type": "string"},
                       "summary": {"type": "string"}, "status": {"type": "string"},
                       "verification_status": {"type": "string"},
                       "source_updated_at": {"type": "string"},
                       "attributes": {"type": "object"}}, "additionalProperties": True})
    paths = {"/manifest.json": {"get": {"summary": "Collections and coverage", "responses": {"200": {"description": "Manifest"}}}}}
    for slug in manifest["collections"]:
        paths[f"/{slug}.json"] = {"get": {"summary": f"Read the {slug} collection; follow pages for the full set",
                                             "responses": {"200": {"description": "JSON collection"}}}}
    _write(api / "openapi.json", {"openapi": "3.1.0", "info": {"title": name + " static API", "version": SCHEMA_VERSION,
                        "description": "Versioned static snapshots; no server-side search or query parameters."},
             "servers": [{"url": base + "api/v1"}], "paths": paths})
    slugs = sorted(manifest["collections"])
    links = "".join(f'<li><a href="{html.escape(base + "api/v1/" + slug + ".json")}">{html.escape(slug)}</a> ({manifest["collections"][slug]["record_count"]} registros)</li>' for slug in slugs)
    docs = f'''<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>API para desarrolladores | {html.escape(name)}</title><meta name="description" content="Datos públicos versionados, fuentes y ejemplos de consulta de {html.escape(name)}"><link rel="canonical" href="{base}developers/"></head><body><main style="max-width:850px;margin:3rem auto;padding:1rem;font:1.1rem/1.6 system-ui"><a href="{base}">← {html.escape(name)}</a><h1>API pública para desarrolladores</h1><p>Version 1: instantáneas JSON de solo lectura. La fecha de generación no equivale a la fecha de cada fuente. Contrasta siempre el estado en el documento enlazado.</p><p>Read-only versioned JSON snapshots. Publication is not a guarantee of completeness, live status or rights over upstream data.</p><h2>Colecciones</h2><ul>{links}</ul><p><a href="{base}api/v1/manifest.json">Manifiesto</a> · <a href="{base}api/v1/openapi.json">OpenAPI</a> · <a href="{base}api/v1/record.schema.json">JSON Schema</a> · <a href="{base}api/v1/README.md">Diccionario y límites / data dictionary</a></p><h2>Ejemplos</h2><pre>curl -s {base}api/v1/manifest.json</pre><pre>import requests\nbase = "{base}api/v1/"\nmanifest = requests.get(base + "manifest.json", timeout=10).json()\nfirst = requests.get(next(iter(manifest["collections"].values()))["url"], timeout=10).json()\nprint(first["items"][0]["source_url"])</pre><pre>const base = "{base}api/v1/";\nconst manifest = await (await fetch(base + "manifest.json")).json();\nconsole.log(manifest.collections);</pre><p>Las colecciones grandes muestran la primera partición en el endpoint principal. Recorre <code>pages</code> para consultar el total; los archivos de partición contienen 250 registros como máximo. Una IA debe conservar <code>source_url</code>, <code>status</code> y fecha; la API no realiza razonamiento ni filtra dinámicamente.</p></main></body></html>'''
    (site / "developers").mkdir(exist_ok=True)
    (site / "developers/index.html").write_text(docs, encoding="utf-8")
    (api / "index.html").write_text('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=manifest.json"><a href="manifest.json">API manifest</a>', encoding="utf-8")
    (api / "README.md").write_text(
        f"# {name} API v1 / developer guide\n\nVersioned, read-only JSON snapshots: {base}api/v1/manifest.json.\n\n"
        "Each item has an id, title and source_url. Other fields are optional. `attributes` preserves selected source fields without claiming independent verification. "
        "`generated_at` is when this API snapshot was assembled; `source_updated_at` is supplied when known. "
        "`record_count` is the count of records published in this collection, not a census of Chile. "
        "For large datasets, the main URL includes the first page; enumerate `pages` to retrieve every record (do not double count the preview). "
        "No server-side filters, freshness guarantee, medical advice, or redistribution license for third-party sources is implied. "
        "Always cite the original source and consult its current status. The English description here is the quick guide; fields and scopes are in the manifest and each collection.\n\n"
        "## curl\n\n`curl -s " + base + "api/v1/manifest.json`\n\n"
        "## Python\n\n`import requests; print(requests.get('" + base + "api/v1/manifest.json', timeout=10).json()['collections'])`\n\n"
        "## JavaScript\n\n`fetch('" + base + "api/v1/manifest.json').then(r => r.json()).then(console.log)`\n\n"
        "## Errors and changes\n\nMissing files return GitHub Pages HTTP 404. Invalid JSON indicates a deployment failure. "
        "v1 is generated from the repository's published snapshots; breaking field changes require a new major version. "
        "Check the manifest `generated_at` and repository history for updates.\n", encoding="utf-8")
    return manifest
