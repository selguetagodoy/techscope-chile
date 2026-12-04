"""Post-build verification of the published connectivity route (runs before upload).

Fails the deployment if the generated page lost its static findings, headline
figures, structured data, downloads or checksum manifest. GitHub Pages then keeps
serving the previous valid deployment.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--site", type=Path, default=Path("site"))
    route = p.parse_args().site / "conectividad"
    html = (route / "index.html").read_text(encoding="utf-8")
    problems = []
    if len(re.findall(r'<article class="insight[^"]*" id="hallazgo-', html)) < 6:
        problems.append("fewer than 6 static findings")
    for kpi in ("lead-5g", "lead-share", "lead-speed", "lead-latency"):
        m = re.search(r'id="' + kpi + r'"[^>]*>([^<]*)<', html)
        if not m or m.group(1).strip() in ("", "—"):
            problems.append(f"headline {kpi} not pre-rendered")
    m = re.search(r'<script id="connectivity-dataset" type="application/ld\+json">(.*?)</script>', html, re.S)
    try:
        graph = json.loads(m.group(1)) if m else None
        if not graph or graph[0].get("@type") != "Dataset" or len(graph[0].get("distribution", [])) < 8:
            problems.append("Dataset JSON-LD incomplete")
    except json.JSONDecodeError as exc:
        problems.append(f"Dataset JSON-LD invalid: {exc}")
    if 'rel="canonical" href="https://selguetagodoy.github.io/techscope-chile/conectividad/"' not in html:
        problems.append("canonical missing")
    if "data-legacy-only" in html:
        problems.append("legacy notice leaked into TechScope route")
    manifest = json.loads((route / "data/manifest.json").read_text(encoding="utf-8"))
    for f in manifest["files"]:
        path = route / f["path"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            problems.append(f"manifest mismatch: {f['path']}")
    for href in re.findall(r'href="((?:data|geo)/[^"#?]+)"', html):
        if not (route / href).is_file():
            problems.append(f"broken download: {href}")
    if problems:
        print("Connectivity route check FAILED:\n- " + "\n- ".join(problems))
        return 1
    print(f"Connectivity route check passed: {len(manifest['files'])} files, upstream {manifest['upstream_commit'][:7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
