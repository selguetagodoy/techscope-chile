"""Submit only new, modified or removed canonical URLs after a successful deployment."""
import hashlib
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree as ET

BASE = "https://selguetagodoy.github.io/techscope-chile/"
HOST = "selguetagodoy.github.io"
KEY = "c3df44b147d2454d98c471a82d5bb120"
KEY_URL = BASE + KEY + ".txt"
SITE = Path("site")
STATE = Path(".indexnow-state.json")
ENDPOINT = "https://api.indexnow.org/indexnow"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}

def current_manifest():
    root = ET.parse(SITE / "sitemap.xml")
    result = {}
    for loc in root.findall(".//s:loc", NS):
        url = loc.text or ""
        if not url.startswith(BASE) or url == BASE + "buscar/":
            continue
        route = url[len(BASE):]
        file = SITE / (route + "index.html" if not route or route.endswith("/") else route)
        if file.is_file():
            result[url] = hashlib.sha256(file.read_bytes()).hexdigest()
    if not result or BASE not in result:
        raise RuntimeError("Sitemap empty or home missing")
    return result

def confirm_key():
    for attempt in range(5):
        try:
            with urlopen(KEY_URL, timeout=15) as response:
                if response.read().decode("utf-8").strip() == KEY:
                    return
        except (URLError, TimeoutError):
            pass
        if attempt < 4:
            time.sleep(10)
    raise RuntimeError("Published IndexNow key not yet reachable")

def main():
    current = current_manifest()
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    changed = sorted({u for u, digest in current.items() if old.get(u) != digest} |
                     {u for u in old if u.startswith(BASE) and u not in current})
    print(f"Canonical pages: {len(current)}; new/changed/removed: {len(changed)}")
    if changed:
        confirm_key()
        for offset in range(0, len(changed), 1000):
            urls = changed[offset:offset+1000]
            body = json.dumps({"host": HOST, "key": KEY, "keyLocation": KEY_URL, "urlList": urls}).encode()
            req = Request(ENDPOINT, data=body, headers={"Content-Type":"application/json; charset=utf-8", "User-Agent":"TechScope-IndexNow/1.0"})
            with urlopen(req, timeout=30) as response:
                if response.status not in (200, 202):
                    raise RuntimeError(f"IndexNow returned {response.status}")
                print(f"IndexNow HTTP {response.status}: {len(urls)} URLs notified")
    STATE.write_text(json.dumps(current, sort_keys=True), encoding="utf-8")

if __name__ == "__main__":
    main()
