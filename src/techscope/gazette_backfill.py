"""Backfill official gazette by calendar date. Existing records are preserved."""
import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

from techscope.connectors.diario_oficial import fetch
from techscope.pipeline import _merge, iso, now_utc
from techscope.storage import DATA, ROOT, atomic_json, read_json

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--workers", type=int, default=4, choices=range(1,7))
    args=p.parse_args()
    start=datetime.fromisoformat(args.start)
    end=datetime.fromisoformat(args.end)
    if start>end or (end-start).days>366: p.error("Invalid date range")
    source=next(s for s in read_json(ROOT/"config/sources.json",{})["sources"] if s["id"]=="diario-oficial")
    source=dict(source,lookback_days=1)
    records=read_json(DATA/"records.json",[])
    before={r["id"] for r in records}
    dates=[start+timedelta(days=i) for i in range((end-start).days+1)]
    def one(day):
        try:
            items=fetch(source,{},day,[])
            if any(not r["published_at"].startswith(day.date().isoformat()) for r in items):
                raise ValueError("date mismatch")
            return day.date().isoformat(),items,None
        except Exception as e:
            return day.date().isoformat(),[],str(e)[:300]
    stamp=iso(now_utc())
    results={}
    new=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(one,d) for d in dates]):
            day,items,error=future.result()
            results[day]={"matched":len(items),"error":error}
            if not error: new.extend(items)
            print(day,len(items),error or "OK",flush=True)
    # Only add new CVEs; do not overwrite more recent capture metadata or snapshots.
    incoming={r["id"]:r for r in new if r["id"] not in before}
    added,changed=_merge(records,list(incoming.values()),stamp)
    atomic_json(DATA/"records.json",records)
    history=read_json(DATA/"gazette_backfill.json",{"days":{}})
    history["days"].update(results)
    history["last_run_at"]=stamp
    history["source"]="Diario Oficial, ediciones electronicas; normas generales y particulares; cobertura tematica"
    atomic_json(DATA/"gazette_backfill.json",history)
    print("SUMMARY",json.dumps({"added":added,"total_gazette":sum(r.get("source_id")==source["id"] for r in records),"days_ok":sum(v["error"] is None for v in results.values()),"days_failed":sum(v["error"] is not None for v in results.values()),"by_month":dict(Counter(r["published_at"][:7] for r in incoming.values()))}),flush=True)
if __name__=="__main__":
    main()
