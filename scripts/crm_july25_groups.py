from pathlib import Path
import requests,json,csv,hashlib
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
u=B+'/Estaciones_CRM_Julio2025_dpa/MapServer/0'
m=requests.get(u,params={'f':'json'},timeout=30).json()
print('FIELDS',[(f['name'],f.get('alias'),f['type'],f.get('domain')) for f in m.get('fields',[]) if f['name'] in ('empresa','cod_ine','cod_com','tite_cod','tiem_cod','tsu_codigo','tee_codigo','tzce_codig','tpe_codigo')],flush=True)
p={'where':'1=1','groupByFieldsForStatistics':'cod_ine,empresa','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
r=requests.get(u+'/query',params=p,timeout=50);r.raise_for_status();j=r.json();a=[x['attributes'] for x in j.get('features',[])]
print('GROUPS',len(a),'SUM',sum(x['n'] for x in a),'TRANSFER',j.get('exceededTransferLimit'),'ERROR',j.get('error'),flush=True)
print('SAMPLE',ascii(a[:4]),flush=True)
if a and not j.get('exceededTransferLimit') and sum(x['n'] for x in a)==58131:(D/'crm_july25_groups.json').write_bytes(r.content)
