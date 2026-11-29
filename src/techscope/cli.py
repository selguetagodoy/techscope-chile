from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone

from .pipeline import build_site, collect
from .reports import generate
from .storage import DATA, atomic_json, read_json

CRON_COLLECT = "13 0,3,6,9,12,15,18,21 * * *"
CRON_DAILY_AM = "5 8 * * *"
CRON_DAILY_NOON = "5 12 * * *"
CRON_DAILY_PM = "35 16 * * *"
CRON_DAILY_REFRESH = "23 5 * * *"
CRON_LINKS = "43 4 * * *"
CRON_WEEKLY = "0 20 * * 0"
CRON_PURCHASES = "0 6 * * *"
CRON_MONTHLY = "27 8 1 * *"


def check_links(limit: int = 200):
    import requests

    records = read_json(DATA / "records.json", [])
    state = read_json(DATA / "state.json", {"http": {}, "sources": {}, "report_cursors": {}})
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    session = requests.Session()
    session.headers.update({"User-Agent": "TechScopeChile/0.1 (+public information index)"})
    checked = 0
    if records:
        previous_id = state.get("link_cursor_id")
        previous_index = next((i for i, record in enumerate(records) if record.get("id") == previous_id), -1)
        cursor = (previous_index + 1) % len(records)
        indices = [(cursor + step) % len(records) for step in range(min(limit, len(records)))]
    else:
        cursor, indices = 0, []
    for index in indices:
        record = records[index]
        url = record.get("url")
        if not url:
            continue
        try:
            response = session.head(url, allow_redirects=True, timeout=(6, 12))
            if response.status_code in (403, 405, 501):
                response.close()
                response = session.get(url, headers={"Range": "bytes=0-0"}, stream=True, allow_redirects=True, timeout=(6, 12))
            record["link_check"] = {
                "checked_at": now,
                "status_code": response.status_code,
                "status": "ok" if 200 <= response.status_code < 400 else "http_error",
                "final_url": response.url,
            }
            response.close()
        except requests.RequestException as exc:
            record["link_check"] = {"checked_at": now, "status": "error", "error": str(exc)[:220]}
        checked += 1
    if records:
        state["link_cursor_id"] = records[indices[-1]].get("id") if indices else state.get("link_cursor_id")
    atomic_json(DATA / "records.json", records)
    atomic_json(DATA / "state.json", state)
    build_site()
    logging.info("Comprobación de enlaces: %d registros", checked)


def run_schedule(cron: str | None):
    """Run the operation associated with the scheduled GitHub Actions cron string."""
    if not cron:
        collect(force=True)
        generate("daily")
        build_site()
        return
    cron = cron.strip().strip("'").strip('"')
    if cron == CRON_PURCHASES:
        collect(force=True, only_source="chilecompra-licitaciones")
    elif cron in {CRON_COLLECT, CRON_DAILY_REFRESH}:
        collect(force=False, exclude_sources=("chilecompra-licitaciones",))
    elif cron in {CRON_DAILY_AM, CRON_DAILY_NOON, CRON_DAILY_PM}:
        generate("daily")
        build_site()
    elif cron == CRON_LINKS:
        check_links()
    elif cron == CRON_WEEKLY:
        generate("weekly")
        build_site()
    elif cron == CRON_MONTHLY:
        generate("monthly")
        build_site()
    else:
        raise ValueError(f"No hay tarea asociada al cron de GitHub: {cron}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="techscope", description="Captura y publicación de datos estructurados de TechScope Chile")
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect", help="consulta conectores y normaliza nuevos registros")
    collect_parser.add_argument("--force", action="store_true", help="ignora el intervalo por fuente")
    collect_parser.add_argument("--source", action="append", default=[], help="ID de fuente; repetible para recuperación selectiva")
    sub.add_parser("build", help="prepara los JSON estáticos que consume el sitio")
    report_parser = sub.add_parser("report", help="genera reporte desde los registros recopilados")
    report_parser.add_argument("--kind", choices=("daily", "weekly", "monthly"), default="daily")
    schedule_parser = sub.add_parser("schedule", help="ejecuta la tarea asociada a schedule de GitHub Actions")
    schedule_parser.add_argument("--cron", default=None, help="valor exacto de github.event.schedule; vacío = captura manual forzada")
    sub.add_parser("check-links", help="valida los enlaces recientes sin eliminar registros")
    args = parser.parse_args(argv)
    if args.command == "collect":
        if args.source:
            from .storage import ROOT
            configured = {s['id'] for s in read_json(ROOT / 'config/sources.json', {}).get('sources', []) if s.get('enabled', True)}
            unknown = set(args.source) - configured
            if unknown:parser.error('Fuentes no activas: '+', '.join(sorted(unknown)))
            for source in dict.fromkeys(args.source):
                collect(force=args.force, only_source=source)
        else:
            collect(force=args.force)
    elif args.command == "build":
        build_site()
    elif args.command == "report":
        print(generate(args.kind))
        build_site()
    elif args.command == "schedule":
        run_schedule(args.cron)
    elif args.command == "check-links":
        check_links()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()

