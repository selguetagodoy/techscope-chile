import requests,json,csv,hashlib
from pathlib import Path
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
S=requests.Session()
S.headers['User-Agent']='TechScope-Chile public research'
def get(u,p):
 r=S.get(u,params=p,timeout=(10,65));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j
u=B+'/Of468_Infraco_RedAcceso/MapServer/0'
m=get(u,{'f':'json'})
print('CRS',m['extent']['spatialReference']['wkid'],flush=True)
stats=[{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'},{'statisticType':'sum','onStatisticField':'st_length(shape)','outStatisticFieldName':'length_sum'},{'statisticType':'count','onStatisticField':'st_length(shape)','outStatisticFieldName':'length_n'}]
try:
 j=get(u+'/query',{'where':'1=1','groupByFieldsForStatistics':'f_regi_n,f_comuna,f_tecnologi','outStatistics':json.dumps(stats),'returnGeometry':'false','f':'json'})
 print('GROUPS',len(j['features']),j.get('exceededTransferLimit'),j['features'][:2],flush=True)
 a=[x['attributes'] for x in j['features']]
 assert sum(x['n'] for x in a)==311419 and not j.get('exceededTransferLimit')
 (D/'infraco_length_groups.json').write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf8')
 print('SUM',sum(x['length_sum'] or 0 for x in a),'LENGTH COUNT',sum(x['length_n'] for x in a),flush=True)
except Exception as e:print('STAT_ERROR',type(e).__name__,str(e)[:350],flush=True)
# Confirm whether the source length attribute matches geometries in native CRS.
try:
 j=get(u+'/query',{'where':'1=1','outFields':'objectid,st_length(shape)','returnGeometry':'true','outSR':32719,'resultRecordCount':10,'f':'json'})
 (D/'infraco_length_sample.json').write_text(json.dumps(j,ensure_ascii=False),encoding='utf8')
 print('SAMPLE',[(x['attributes'],len(x.get('geometry',{}).get('paths',[]))) for x in j.get('features',[])],flush=True)
except Exception as e:print('SAMPLE_ERROR',type(e).__name__,str(e)[:350],flush=True)
