"""Public historical source inventory; each entry is a checkpoint, not processed coverage."""
from pathlib import Path
import csv,json,hashlib,requests,concurrent.futures,time
D=Path(__file__).parent
src=D/'techscope-census-research/data/rnc/research-warehouse/registro_estado_capas_historicas.csv'
out=D/'historical_catalog_audit';out.mkdir(exist_ok=True)
with src.open(encoding='utf8') as f:rows=list(csv.DictReader(f))
assert len(rows)==125
def get(u,p):
 r=requests.get(u,params=p,timeout=(10,25));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(str(j['error'])[:200])
 return j,hashlib.sha256(r.content).hexdigest()
def check(r):
 key=r['servicio']+'_'+r['capa'];p=out/(key+'.json')
 if p.exists():return
 v={**r}
 try:
  m,h=get(r['url'],{'f':'json'})
  v.update(metadata_sha256=h,geometry_type=m.get('geometryType'),capabilities=m.get('capabilities'),min_scale=m.get('minScale'),max_scale=m.get('maxScale'),max_record_count=m.get('maxRecordCount'),fields=[{'name':f['name'],'type':f['type'],'alias':f.get('alias')} for f in m.get('fields',[])])
  if 'Query' in (m.get('capabilities') or ''):
   c,h=get(r['url']+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'})
   v.update(source_count=c['count'],count_response_sha256=h,status='public_metadata_count')
  else:v.update(status='metadata_only')
 except Exception as e:v.update(status='error',error=type(e).__name__+': '+str(e)[:250])
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(p)
 print('CATALOG',r['periodo_nominal'],r['nombre'],v.get('source_count'),v['status'],flush=True)
 time.sleep(.2)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(check,rows))
print('DONE',len(list(out.glob('*.json'))),flush=True)
