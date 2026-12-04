from pathlib import Path
D=Path(__file__).parent
p=D/'historical_paged_original.py';s=p.read_text(encoding='utf8')
a="   j,raw=get(u+'/query',{'where':'1=1','outFields':key,'returnGeometry':'true','outSR':4326,'orderByFields':key+' ASC','resultOffset':start,'resultRecordCount':len(expected),'f':'geojson'})"
assert a in s
s=s.replace(a,"""   # Split a failed page into smaller documented public pagination requests.
   def fetch(offset,ids):
    params={'where':'1=1','outFields':key,'returnGeometry':'true','outSR':4326,'orderByFields':key+' ASC','resultOffset':offset,'resultRecordCount':len(ids),'f':'geojson'}
    try:
     x,b=get(u+'/query',params)
     assert len(x['features'])==len(ids) and sorted(v['properties'][key] for v in x['features'])==ids
     return x,b
    except requests.HTTPError as exc:
     if exc.response.status_code!=500 or len(ids)<=25:raise
     mid=len(ids)//2;print('SPLIT',stem,offset,len(ids),flush=True);time.sleep(.5)
     left,lr=fetch(offset,ids[:mid]);right,rr=fetch(offset+mid,ids[mid:])
     j={'type':'FeatureCollection','features':left['features']+right['features']}
     j['source_subresponses_sha256']=[hashlib.sha256(lr).hexdigest(),hashlib.sha256(rr).hexdigest()]
     return j,json.dumps(j,separators=(',',':')).encode('utf8')
   j,raw=fetch(start,expected)""")
s=s.replace("'sha256_http':hashlib.sha256(raw).hexdigest()", "'sha256_cached_response':hashlib.sha256(raw).hexdigest(),'response_kind':'composite_verified_pages' if 'source_subresponses_sha256' in j else 'raw_http','subresponses_sha256':j.get('source_subresponses_sha256')")
s=s[:s.index("spec=[('2022-12'")]+"""spec=[('2023-12','Movistar','3G','Coberturas_dic_2023',39)]
for a in spec:
 try:run(*a)
 except Exception as e:print('FAILED',a,type(e).__name__,str(e)[:300],flush=True)
"""
(D/'historical_paged_adaptive.py').write_bytes(s.encode('utf8'))
print('Prepared adaptive extraction')
