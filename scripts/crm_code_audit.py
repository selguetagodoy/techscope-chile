from pathlib import Path
import requests,json,csv,collections
D=Path(__file__).parent
u='https://licancabur.subtel.gob.cl/server/rest/services/Estaciones_CRM_Julio2025_dpa/MapServer/0'
m=requests.get(u,params={'f':'json'},timeout=25).json()
print('FIELDS',ascii([(f['name'],f.get('alias')) for f in m['fields']]),flush=True)
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:valid={int(x['codigo_comuna']) for x in csv.DictReader(f)}
a=[x['attributes'] for x in json.loads((D/'crm_july25_groups.json').read_bytes())['features']]
bad=sorted({x['cod_ine'] for x in a if x['cod_ine'] not in valid})
print('BAD_CODES',bad,flush=True)
p={'where':'1=1','groupByFieldsForStatistics':'cod_ine,cod_com,cod_reg,cod_prov,empresa','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
r=requests.get(u+'/query',params=p,timeout=60);r.raise_for_status();j=r.json();rows=[x['attributes'] for x in j.get('features',[])]
print('GROUPS',len(rows),'SUM',sum(x['n'] for x in rows),'TRANSFER',j.get('exceededTransferLimit'),flush=True)
if not j.get('exceededTransferLimit') and sum(x['n'] for x in rows)==58131:
 (D/'crm_july25_alternate_codes.json').write_bytes(r.content)
 print('BAD_SAMPLE',ascii([x for x in rows if x['cod_ine'] in bad][:12]),flush=True)
