"""Conservative official dated indexes: SII acts and institutional announcements."""
import re
from datetime import date
from urllib.parse import urljoin,urlsplit
from lxml import html
from .common import get_url,make_record,FetchError
from ..editorial import normalized

MONTHS={k:i+1 for i,k in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
MONTHS.update({k[:3]:v for k,v in list(MONTHS.items())})
NUMERIC=re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d{2})\b")
WORDS=re.compile(r"\b(\d{1,2})\s+(?:de\s+)?([a-z]+),?\s+(?:del?\s+)?(20\d{2})\b")
ISO=re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")

def dates_in(text):
    text=normalized(text)
    dates=set()
    for pat,fmt in ((NUMERIC,"dmy"),(WORDS,"words"),(ISO,"ymd")):
        for a,b,c in pat.findall(text):
            try:
                y,m,d=(int(a),int(b),int(c)) if fmt=="ymd" else (int(c),MONTHS[b] if fmt=="words" else int(b),int(a))
                dates.add(date(y,m,d).isoformat())
            except (ValueError,KeyError):pass
    return dates

def txt(n):return " ".join(" ".join(n.itertext()).split())

def parse_index(body,base,source,now,encoding=None):
    # Official indexes are UTF-8 unless the response or HTML declares another charset.
    # lxml otherwise guesses Latin-1 for undeclared byte streams and corrupts accents.
    if not encoding and isinstance(body,(bytes,bytearray)):
        declared=re.search(rb"""<meta[^>]+charset\s*=\s*['"]?\s*([\w.-]+)""",body[:4096],re.I)
        if declared:
            encoding=declared.group(1).decode("ascii",errors="ignore")
        elif body.startswith((b"\xff\xfe",b"\xfe\xff")):
            encoding="utf-16"
        else:
            encoding="utf-8"
    parser=html.HTMLParser(encoding=encoding or "utf-8") if isinstance(body,(bytes,bytearray)) else html.HTMLParser()
    doc=html.fromstring(body,parser=parser)
    out={}
    recognized=0
    for a in doc.xpath("//a[@href]"):
        title=txt(a)
        url=urljoin(base,a.get("href"))
        host=urlsplit(url).hostname or ""
        if not (host==source["host"] or host.endswith("."+source["host"])) or not re.search(source["link_pattern"],url,re.I):continue
        if len(title)<12:continue
        if source["mode"]=="government_index":
            if "card-news-a" not in (a.get("class") or "").split():continue
            ds=dates_in(title)
            if len(ds)!=1:continue
            headings=a.xpath(".//h2|.//h3|.//h4|.//h5")
            label=txt(headings[0]) if headings else re.sub(r"^\d{1,2} de [a-z]+ de 20\d{2}\s*","",title,flags=re.I)
            desc=""
        elif source["mode"]=="media_index":
            # Only explicit dated article URLs and actual headline links, not navigation or teaser links.
            ancestor_class=source.get("headline_ancestor_class")
            if ancestor_class:
                if not any(ancestor_class in (p.get("class") or "").split() for p in a.iterancestors()):continue
            elif "d-main-card__permalink" not in (a.get("class") or "").split():continue
            m=re.search(r"/(20\d{2})/(\d{2})/(\d{2})/",urlsplit(url).path)
            if not m:continue
            try:ds={date(*map(int,m.groups())).isoformat()}
            except ValueError:continue
            caption=next((p for p in a.iterancestors() if p.tag=="figcaption"),None)
            desc=""
            if caption is not None:
                desc=next((txt(x) for x in caption.xpath(".//a[@href]") if x is not a and urljoin(base,x.get("href"))==url and txt(x)!=title),"")
            desc=desc[:source.get("summary_limit",180)]
            label=title
        elif source["mode"]=="sii":
            if not re.match(r"(?i)(circular|resoluci[oó]n)\b",title):continue
            ds=dates_in(title)
            if len(ds)!=1:continue
            desc=""
            # Description belongs to the same heading, stopping before the next act.
            heading=next((p for p in a.iterancestors() if p.tag in ("h2","h3","h4","h5","h6")),a)
            for sib in list(heading.itersiblings())[:3]:
                candidate=txt(sib)
                if sib.tag in ("h2","h3","h4","h5","h6") or re.match(r"(?i)(circular|resoluci[oó]n|fuente:)",candidate):break
                if candidate:desc=candidate[:450];break
            if not desc:
                parent=heading.getparent()
                if parent is not None:
                    candidate=txt(parent)
                    if len(candidate)<1400 and candidate.startswith(title):
                        desc=re.split(r"(?i)fuente:",candidate[len(title):].strip())[0][:450]
            if not desc:continue
            label=title+" — "+desc
        else:
            ds=set()
            desc=""
            label=title
            for p in list(a.iterancestors())[:5]:
                candidate=txt(p)
                if len(candidate)>1800:break
                # Never assign a date from an unrelated article in a list.
                article_links={urljoin(base,x.get("href")) for x in p.xpath(".//a[@href]") if re.search(source["link_pattern"],urljoin(base,x.get("href")),re.I)}
                if len(article_links)>1:break
                cand_dates=dates_in(candidate)
                if len(cand_dates)>1:break
                if len(cand_dates)==1:
                    ds=cand_dates
                    desc=candidate[:500]
                    break
        if len(ds)!=1:continue
        day=next(iter(ds))
        if day>now.date().isoformat():continue
        recognized+=1
        if not any(normalized(t) in normalized(label+" "+desc) for t in source["terms"]):continue
        if source["mode"]!="sii" and day<date(now.year-1,1,1).isoformat():continue
        record=make_record(source=source,external_id=url,title=label,url=url,summary=desc,published_at=day,organization=source["organization"],record_type=source["record_type"],extra={"date_basis":"Fecha del acto declarada en índice" if source["mode"]=="sii" else ("Fecha en URL del articulo" if source["mode"]=="media_index" else "Fecha de publicación en listado institucional")})
        if record:out[url]=record
    if not recognized:raise FetchError("No se reconocieron entradas oficiales fechadas; se conserva el snapshot anterior.")
    return list(out.values())

def fetch(source,state,now,records):
    url=source["url"].format(year=now.year)
    body,response=get_url(url,state,source["id"]+":"+str(now.year),accept="text/html,application/xhtml+xml")
    if body is None:return []
    content_type=response.headers.get("Content-Type","")
    charset=re.search(r"""(?i)\bcharset\s*=\s*['"]?([\w.-]+)""",content_type)
    encoding=charset.group(1) if charset else None
    return parse_index(body,response.url,source,now,encoding)
