from pathlib import Path
import requests,csv,json,hashlib
D=Path(__file__).parent;out=D/'techscope-census-research/data/rnc/research-warehouse'
u='https://licancabur.subtel.gob.cl/server/rest/services/Estaciones_CRM_Julio2025_dpa/MapServer/0'
rows=[];meta=[]
for field in ('caes_perio','tite_cod','tiem_cod','tsu_codigo','tee_codigo','tzce_codig','tpe_codigo'):
 params={'where':'1=1','groupByFieldsForStatistics':'empresa,'+field,'outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
 r=requests.get(u+'/query',params=params,timeout=45);r.raise_for_status();j=r.json();a=[x['attributes'] for x in j['features']]
 assert not j.get('exceededTransferLimit') and sum(x['n'] for x in a)==58131
 rows.extend({'empresa_original':x['empresa'],'campo_original':field,'valor_original':x[field],'registros':x['n']} for x in a)
 meta.append({'field':field,'groups':len(a),'sha256_response':hashlib.sha256(r.content).hexdigest()})
 print('PROFILE',field,len(a),ascii(sorted(set(str(x[field]) for x in a)))[:500],flush=True)
p=out/'crm_2025_07_perfil_campos.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
(out/'crm_2025_07_perfil_campos.metadata.json').write_bytes((json.dumps({'source':u,'fields':meta,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'limitations':'Source codes without confirmed codebook, no inferred technology or activity categories. Each field independently partitions the same 58,131 records; do not sum across fields.'},indent=2)+'\n').encode('utf8'))
print('COMPLETE',len(rows),flush=True)
