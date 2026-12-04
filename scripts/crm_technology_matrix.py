from pathlib import Path
import requests,json,csv,hashlib,collections,unicodedata
D=Path(__file__).parent;out=D/'techscope-census-research/data/rnc/research-warehouse'
u='https://licancabur.subtel.gob.cl/server/rest/services/Estaciones_CRM_Julio2025_dpa/MapServer/0'
def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def get(p):
 r=requests.get(u+'/query',params=p,timeout=60);r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j,r.content
base=read(out/'crm_estaciones_2025_07_cut_audit.csv')
mapping={(str(x['codigo_ine_original']),x['codigo_com_original'],x['region_codigo_original'],x['comuna_original']):x['codigo_comuna'] for x in base}
known=collections.defaultdict(int)
for x in read(out/'crm_estaciones_2025_07_cut_conciliado.csv'):known[(x['codigo_comuna'],x['empresa_original'])]+=int(x['registros'])
allrows=[];meta=[]
for t in ['2G','3G','4G','5G']:
 where=f"tite_cod='{t}' AND caes_perio=202507"
 count=get({'where':where,'returnCountOnly':'true','f':'json'})[0]['count']
 j,raw=get({'where':where,'groupByFieldsForStatistics':'cod_ine,cod_com,cod_reg,nom_com,empresa','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'})
 a=[x['attributes'] for x in j['features']];assert not j.get('exceededTransferLimit') and sum(x['n'] for x in a)==count
 for x in a:
  key=(str(x['cod_ine']),str(x['cod_com']),str(x['cod_reg']),x['nom_com']);c=mapping[key];assert c
  allrows.append((c,x['empresa'],t,x['n']))
 meta.append({'technology':t,'source_count':count,'groups':len(a),'response_sha256':hashlib.sha256(raw).hexdigest()})
 print('TECH',t,count,len(a),flush=True)
assert sum(x[3] for x in allrows)==58131
g=collections.defaultdict(int);chk=collections.defaultdict(int)
for c,op,t,n in allrows:g[c,op,t]+=n;chk[c,op]+=n
assert dict(chk)==dict(known)
rows=[{'codigo_comuna':c,'empresa_original':op,'tecnologia':t,'periodo':'2025-07','registros':n} for (c,op,t),n in sorted(g.items())]
p=out/'crm_estaciones_2025_07_comuna_empresa_tecnologia.csv';write(p,rows)
(out/'crm_estaciones_2025_07_comuna_empresa_tecnologia.metadata.json').write_bytes((json.dumps({'source':u,'source_period_field':'caes_perio=202507','source_technology_field':'tite_cod','records':58131,'rows':len(rows),'communes':len({x['codigo_comuna'] for x in rows}),'layers':meta,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'limitations':'Observed records by source-coded technology, not unique physical sites, active radio installations, commercial coverage, subscribers or bandwidth; no rows for unreported combinations.'},indent=2)+'\n').encode('utf8'))
print('DONE',len(rows),flush=True)
