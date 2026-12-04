import requests,json
u='https://services5.arcgis.com/hUyD8u3TeZLKPe4T/ArcGIS/rest/services/Censo2024_v2/FeatureServer/5'
m=requests.get(u,params={'f':'json'},timeout=20).json()
print('FIELDS',[(x['name'],ascii(x.get('alias','')),x['type']) for x in m['fields'] if x['name'] in ['CUT','MANZENT','OBJECTID','MZ_BASE_CENSO','n_per','n_vp','n_per_','n_vp_'] or 'base' in x['name'].lower()],flush=True)
p={'where':'CUT=13101','outFields':'CUT,MANZENT,n_per,n_vp,n_per_,n_vp_','returnGeometry':'false','resultRecordCount':5,'f':'json'}
print('SAMPLE',requests.get(u+'/query',params=p,timeout=20).json().get('features'),flush=True)
p={'where':'1=1','groupByFieldsForStatistics':'CUT','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'OBJECTID','outStatisticFieldName':'n'},{'statisticType':'sum','onStatisticField':'n_per','outStatisticFieldName':'pop'},{'statisticType':'sum','onStatisticField':'n_vp','outStatisticFieldName':'viv'},{'statisticType':'count','onStatisticField':'n_per','outStatisticFieldName':'n_pop'},{'statisticType':'count','onStatisticField':'n_vp','outStatisticFieldName':'n_viv'}]),'returnGeometry':'false','orderByFields':'CUT ASC','f':'json'}
r=requests.get(u+'/query',params=p,timeout=60);r.raise_for_status();j=r.json();a=[x['attributes'] for x in j['features']]
print('GROUPS',len(a),'COUNT',sum(x['n'] for x in a),'POP',sum(x['pop'] or 0 for x in a),'VIV',sum(x['viv'] or 0 for x in a),'TRANSFER',j.get('exceededTransferLimit'),flush=True)
print('PILOTS',[x for x in a if x['CUT'] in (13101,1403,8314)],flush=True)
from pathlib import Path
(Path(__file__).parent/'ine_primary_grouped.json').write_text(json.dumps(a,indent=2),encoding='utf8')
