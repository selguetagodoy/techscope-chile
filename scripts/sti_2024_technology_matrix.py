from pathlib import Path
import requests,json,csv,hashlib,collections,unicodedata
D=Path(__file__).parent;out=D/'techscope-census-research/data/rnc/research-warehouse'
u='https://licancabur.subtel.gob.cl/server/rest/services/Estaciones_STI_abril_mayo_2024_dpa/MapServer/0'
S=requests.Session()
def get(p):
 r=S.get(u+'/query',params=p,timeout=60);r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j,r.content
m=S.get(u,params={'f':'json'},timeout=25).json();oid=next(x['name'] for x in m['fields'] if x['type']=='esriFieldTypeOID')
total=get({'where':'1=1','returnCountOnly':'true','f':'json'})[0]['count']
stats=json.dumps([{'statisticType':'count','onStatisticField':oid,'outStatisticFieldName':'n'}])
j,_=get({'where':'1=1','groupByFieldsForStatistics':'tite_cod','outStatistics':stats,'returnGeometry':'false','f':'json'});techs=[x['attributes'] for x in j['features']]
assert sum(x['n'] for x in techs)==total
print('TECHS',ascii(techs),'COUNT',total,flush=True)
def norm(s):return ''.join(c for c in unicodedata.normalize('NFD',str(s or '').casefold()) if unicodedata.category(c)!='Mn').strip()
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:official={r['codigo_comuna']:r for r in csv.DictReader(f)}
idx=collections.defaultdict(list)
for c,r in official.items():idx[(c[:2],norm(r['comuna']))].append(c)
aliases={('coihayque','11','11101'):'11101',('el olivar','06','06111'):'06111'}
rows=[];meta=[]
for t in techs:
 v=t['tite_cod'];where="tite_cod IS NULL" if v is None else "tite_cod='"+v.replace("'","''")+"'"
 j,raw=get({'where':where,'groupByFieldsForStatistics':'cut_com,cut_reg,comuna,empresa','outStatistics':stats,'returnGeometry':'false','f':'json'})
 a=[x['attributes'] for x in j['features']];assert not j.get('exceededTransferLimit') and sum(x['n'] for x in a)==t['n']
 for x in a:
  try:c0=str(int(x['cut_com'])).zfill(5);reg=str(int(x['cut_reg'])).zfill(2)
  except (ValueError,TypeError):c0='';reg=''
  name=norm(x['comuna']);cand=idx[(reg,name)]
  c=cand[0] if len(cand)==1 else aliases.get((name,reg,c0))
  rows.append({'codigo_comuna':c,'cut_original':x['cut_com'],'region_codigo_original':x['cut_reg'],'comuna_original':x['comuna'],'empresa_original':x['empresa'],'tecnologia_original':v,'periodo_nominal':'2024-04/05','registros':x['n'],'estado':'cut_nombre_region_conciliados' if c==c0 and c else 'nombre_region_conciliados' if c else 'sin_cut_validado'})
 meta.append({'technology':v,'source_count':t['n'],'groups':len(a),'sha256_response':hashlib.sha256(raw).hexdigest()})
 print('DONE_TECH',v,t['n'],len(a),flush=True)
assert sum(x['registros'] for x in rows)==total
print('UNMATCHED',ascii(sorted(set((str(x['cut_original']),str(x['comuna_original'])) for x in rows if not x['codigo_comuna']))),flush=True)
p=out/'sti_estaciones_2024_04_05_comuna_empresa_tecnologia.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
m={'source':u,'period':'2024-04/05 nominal, no source period field','total_records':total,'valid_cut_records':sum(x['registros'] for x in rows if x['codigo_comuna']),'unassigned_records':sum(x['registros'] for x in rows if not x['codigo_comuna']),'communes':len({x['codigo_comuna'] for x in rows if x['codigo_comuna']}),'groups':len(rows),'source_technology_field':'tite_cod','layers':meta,'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'limitations':'Do not assume comparable reporting scope to CRM 2025. Records not unique sites or coverage. Source name and region matched against INE 2024, unresolved codes retained.'}
(out/'sti_estaciones_2024_04_05_comuna_empresa_tecnologia.metadata.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('RESULT',json.dumps(m,ensure_ascii=True),flush=True)
