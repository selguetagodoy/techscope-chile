from pathlib import Path
import requests,json,hashlib
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
s=requests.Session()
s.headers['User-Agent']='TechScope-Chile public research'
u=B+'/Of468_Infraco_RedAcceso/MapServer/0'
m=s.get(u,params={'f':'json'},timeout=25).json()
print('CRS',m.get('extent',{}).get('spatialReference'),flush=True)
print('FIELDS',[(x['name'],x['type'],x.get('alias')) for x in m.get('fields',[])],flush=True)
p={'where':'1=1','groupByFieldsForStatistics':'f_regi_n,f_comuna,f_tecnologi','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
r=s.get(u+'/query',params=p,timeout=60);r.raise_for_status();j=r.json()
print('GROUPS',len(j.get('features',[])),'TRANSFER',j.get('exceededTransferLimit'),'ERROR',j.get('error'),flush=True)
a=[x['attributes'] for x in j.get('features',[])]
print('SAMPLE',a[:12],flush=True)
print('COUNT',sum(x['n'] for x in a),flush=True)
assert not j.get('exceededTransferLimit') and sum(x['n'] for x in a)==311419
(D/'infraco_public_groups.json').write_bytes(r.content)
