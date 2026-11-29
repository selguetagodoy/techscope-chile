"""Bounded thematic queries against the public CGR document search API."""
import re
from datetime import date
from urllib.parse import quote
from requests import RequestException
from .common import SESSION, FetchError, make_record, clean_html
from ..editorial import normalized

def parse_hits(payload, source, term, now):
    if isinstance(payload,dict) and (payload.get("timed_out") or payload.get("_shards",{}).get("failed",0)):
        raise FetchError("CGR: respuesta parcial del buscador")
    hits=payload.get("hits") if isinstance(payload,dict) else None
    if not isinstance(hits,dict) or not isinstance(hits.get("hits"),list):
        raise FetchError("CGR: formato de respuesta no reconocido")
    output=[]
    for hit in hits["hits"]:
        if hit.get("_index") not in (None,"cgr-dictamenes"):continue
        row=hit.get("_source") or {}
        doc=str(row.get("doc_id") or hit.get("_id") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9]+",doc):continue
        raw=str(row.get("fecha_documento") or "")[:10]
        try:day=date.fromisoformat(raw)
        except ValueError:continue
        if day>now.date() or day.year<int(source.get("min_year",2024)):continue
        matter=clean_html(str(row.get("materia") or ""))
        descriptors=clean_html(str(row.get("descriptores") or ""))
        if not matter:continue
        if not any(normalized(t) in normalized(matter+" "+descriptors) for t in source.get("query_terms",[term])):continue
        # Query matches may be in document body. Do not infer a legal conclusion.
        subject=matter or descriptors
        title=f"Dictamen {doc} · {subject}"
        record=make_record(source=source,external_id=doc,title=title,
            url="https://www.contraloria.cl/buscadorpdf/dictamenes/"+quote(doc,safe="")+"/html",
            summary=matter, published_at=None,
            organization="Contraloría General de la República",record_type="dictamen",
            extra={"instrument_number":doc,"document_kind":"dictamen","search_topic":term,"document_date":day.isoformat(),"official_index_url":"https://www.contraloria.cl/web/cgr/buscar-jurisprudencia", "attachments":[{"title":"PDF oficial","url":"https://www.contraloria.cl/buscadorpdf/dictamenes/"+quote(doc,safe="")+"/pdf"}],
                   "official_descriptors":descriptors[:400],"date_basis":"Fecha de emisión del documento; publicación no confirmada",
                   "criterion":str(row.get("criterio") or "")[:160]})
        if record:
            record["tags"]=sorted(set(record["tags"]+[term]))
            output.append(record)
    return output

def fetch(source,state,now,records):
    output={}
    for term in source["query_terms"]:
        for page in range(source.get("max_pages_per_query",2)):
            payload={"search":term,"exact_search":False,
                "options":[],
                "order":"date","date_name":"fecha_documento","source":"dictamenes","page":page}
            try:
                response=SESSION.post(source["url"],json=payload,headers={"Accept":"application/json"},timeout=(8,25))
                response.raise_for_status()
                data=response.json()
            except (RequestException,ValueError) as exc:
                raise FetchError("CGR: consulta documental no disponible") from exc
            rows=parse_hits(data,source,term,now)
            for row in rows:
                existing=output.get(row["id"])
                if existing:existing["tags"]=sorted(set(existing["tags"]+row["tags"]))
                else:output[row["id"]]=row
            if len(data["hits"]["hits"])<20:break
    return list(output.values())
