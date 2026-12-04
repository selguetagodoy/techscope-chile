"""Preserve non-identifying historical signal/frequency classifications."""
from pathlib import Path
import requests,json,hashlib,csv,time
D=Path(__file__).parent
src=D/'historical_catalog_audit';out=D/'historical_attribute_profiles';out.mkdir(exist_ok=True)
S=requests.Session()
for p in sorted(src.glob('*.json')):
 target=out/p.name
 if target.exists():continue
 m=json.loads(p.read_bytes());names={f['name'] for f in m['fields']}
 if 'umbral_pot' in names:fields=[f for f in ('tecnologia','frecuencia','umbral_pot') if f in names]
 elif 'threshold' in names:fields=['threshold']
 elif 'lower_boun' in names:fields=[f for f in ('frec','lower_boun','upper_boun') if f in names]
 elif 'class' in names:fields=['class']
 else:
  target.write_text(json.dumps({'source':m['url'],'status':'no_verified_classification_field','source_count':m['source_count']},indent=2),encoding='utf8');continue
 try:
  params={'where':'1=1','groupByFieldsForStatistics':','.join(fields),'outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
  r=S.get(m['url']+'/query',params=params,timeout=(10,35));r.raise_for_status();j=r.json()
  assert 'features' in j and not j.get('exceededTransferLimit')
  rows=[x['attributes'] for x in j['features']];assert sum(x['n'] for x in rows)==m['source_count']
  result={'source':m['url'],'source_count':m['source_count'],'status':'complete_profile','fields':fields,'rows':rows,'response_sha256':hashlib.sha256(r.content).hexdigest()}
  print('PROFILE',m['nombre'],len(rows),flush=True)
 except Exception as e:
  result={'source':m['url'],'source_count':m['source_count'],'status':'failed','error':type(e).__name__+': '+str(e)[:150]}
  print('FAIL',m['nombre'],str(e)[:150],flush=True)
 tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(target)
 time.sleep(.2)
print('DONE',len(list(out.glob('*.json'))),flush=True)
