from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote
import argparse
from collections import Counter

BASE = "https://selguetagodoy.github.io/techscope-chile/"
class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.base = None
        self.links = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "base" and a.get("href") and self.base is None:
            self.base = a["href"]
        if tag in {"a", "link", "script", "img", "iframe", "source"}:
            self.links.extend(a[k] for k in ("href", "src") if a.get(k))

def audit(site: Path):
    """Validate local HTML link and asset destinations without contacting external hosts."""
    base_url = urlsplit(BASE)
    broken = Counter()
    examples = {}
    pages = sorted(site.rglob("*.html"))
    count = 0
    for page in pages:
        doc = _Page()
        doc.feed(page.read_text(encoding="utf-8"))
        document_url = BASE + page.relative_to(site).as_posix()
        resolution_base = urljoin(document_url, doc.base or "")
        for link in doc.links:
            target = urlsplit(urljoin(resolution_base, link))
            if target.netloc != base_url.netloc or not target.path.startswith(base_url.path):
                continue
            count += 1
            relative = unquote(target.path[len(base_url.path):])
            path = site / relative
            if path.is_dir():
                path /= "index.html"
            if not path.is_file():
                broken[relative] += 1
                examples.setdefault(relative, (str(page.relative_to(site)), link))
    return {"pages": len(pages), "references": count, "broken": dict(broken), "examples": examples}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=Path("site"))
    args = parser.parse_args()
    if not (args.site / "index.html").is_file():
        parser.error("No existe una portada estática en el directorio indicado")
    result = audit(args.site)
    print(f"HTML: {result['pages']} | Referencias internas: {result['references']} | Rotas: {sum(result['broken'].values())}")
    for target, count in result["broken"].items():
        print(f"{count} x {target}: {result['examples'][target]}")
    raise SystemExit(bool(result["broken"]))

if __name__ == "__main__":
    main()
