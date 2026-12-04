"""Cache-bust shared TechScope assets by actual content without changing URLs of pages or data."""
from pathlib import Path
from hashlib import sha256
import argparse
import re

SHARED = (
    "styles.css", "fonts.css", "app.js", "navigation.js", "regulatory.js", "native-nav.js",
    "sector-intelligence.css", "sector-intelligence.js", "sector.js",
    "digital-inclusion.js", "compare.js", "homologaciones.js",
)

def version_assets(site):
    site=Path(site)
    hashes={name:sha256((site/"assets"/name).read_bytes()).hexdigest()[:12]
            for name in SHARED if (site/"assets"/name).is_file()}
    if not hashes:
        raise RuntimeError("Shared assets directory missing")
    names="|".join(re.escape(name) for name in hashes)
    pattern=re.compile(r'((?:href|src)=["\'])(?P<path>(?:\./|(?:\.\./)*)assets/(?P<name>'+names+r'))(?:\?v=[^"\']*)?(?=["\'])')
    changed=0
    for page in site.rglob("*.html"):
        original=page.read_text(encoding="utf8")
        new=pattern.sub(lambda m:m[1]+m["path"]+"?v="+hashes[m["name"]],original)
        if new!=original:
            page.write_text(new,encoding="utf8")
            changed+=1
    return changed

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,default=Path("site"))
    args=parser.parse_args()
    print("Versioned HTML pages:",version_assets(args.site))
