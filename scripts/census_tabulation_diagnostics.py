import requests,json
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
b='https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2024/FeatureServer'
s=requests.Session();s.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504])))
out=[]
for i in (0,1):
 u=f'{b}/{i}/query'
 p={'where':'1=1','groupByFieldsForStatistics':'CUT,MZ_BASE_CENSO','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'OBJECTID','outStatisticFieldName':'n_features'},{'statisticType':'sum','onStatisticField':'n_per','outStatisticFieldName':'pop'},{'statisticType':'sum','onStatisticField':'n_vp','outStatisticFieldName':'viv'},{'statisticType':'count','onStatisticField':'n_per','outStatisticFieldName':'n_pop_nonnull'},{'statisticType':'count','onStatisticField':'n_vp','outStatisticFieldName':'n_viv_nonnull'}]),'returnGeometry':'false','f':'json','orderByFields':'CUT ASC,MZ_BASE_CENSO ASC'}
 r=s.get(u,params=p,timeout=(10,60));r.raise_for_status();j=r.json()
 assert 'features' in j and not j.get('exceededTransferLimit'),str(j)[:500]
 a=[{'layer':i,**x['attributes']} for x in j['features']];out.extend(a)
 count=s.get(u,params={'where':'1=1','returnCountOnly':'true','f':'json'},timeout=30).json()['count']
 assert sum(x['n_features'] for x in a)==count
 print('LAYER',i,'count',count,'groups',len(a),'codes',len(set(x['CUT'] for x in a)),flush=True)
 for x in a:
  if x['CUT'] in (13101,1403,8314):print(x,flush=True)
p=Path(__file__).parent/'census_tabulation_diagnostics.json'
p.write_text(json.dumps(out,indent=2),encoding='utf8')
print('SAVED',len(out),flush=True)
