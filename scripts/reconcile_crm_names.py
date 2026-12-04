from pathlib import Path
import requests,json,csv,hashlib,unicodedata,collections
D=Path(__file__).parent;R=D/'techscope-census-research';out=R/'data/rnc/research-warehouse'
u='https://licancabur.subtel.gob.cl/server/rest/services/Estaciones_CRM_Julio2025_dpa/MapServer/0'
p={'where':'1=1','groupByFieldsForStatistics':'cod_ine,cod_com,cod_reg,nom_com,empresa','outStatistics':json.dumps([{'statisticType':'count','onStatisticField':'objectid','outStatisticFieldName':'n'}]),'returnGeometry':'false','f':'json'}
r=requests.get(u+'/query',params=p,timeout=60);r.raise_for_status();j=r.json();a=[x['attributes'] for x in j['features']]
assert not j.get('exceededTransferLimit') and sum(x['n'] for x in a)==58131
def norm(s):return ''.join(c for c in unicodedata.normalize('NFD',str(s or '').casefold()) if unicodedata.category(c)!='Mn').strip()
with (D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8') as f:official=list(csv.DictReader(f))
idx=collections.defaultdict(list)
for x in official:idx[(x['codigo_comuna'][:2],norm(x['comuna']))].append(x['codigo_comuna'])
mapping={};rows=[]
for x in a:
 try:reg=str(int(x['cod_reg'])).zfill(2)
 except (ValueError,TypeError):reg=''
 candidates=idx[(reg,norm(x['nom_com']))]
 c=candidates[0] if len(candidates)==1 else None
 # A valid numerical code alone cannot establish identity when the source uses historic DPA.
 key=(x['cod_ine'],x['cod_com'],x['cod_reg'],x['nom_com'])
 mapping[key]=c
 rows.append({'codigo_comuna':c,'codigo_ine_original':x['cod_ine'],'codigo_com_original':x['cod_com'],'region_codigo_original':x['cod_reg'],'comuna_original':x['nom_com'],'empresa_original':x['empresa'],'registros':x['n'],'periodo_nominal':'2025-07','estado':'nombre_region_conciliados' if c else 'sin_cut_validado'})
print('MATCHED',sum(x['registros'] for x in rows if x['codigo_comuna']),'UNMATCHED',sum(x['registros'] for x in rows if not x['codigo_comuna']),'COMMUNES',len({x['codigo_comuna'] for x in rows if x['codigo_comuna']}),flush=True)
print('UNMATCHED_NAMES',ascii(sorted(set((x['comuna_original'],x['region_codigo_original']) for x in rows if not x['codigo_comuna']))),flush=True)
p=out/'crm_estaciones_2025_07_cut_audit.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
group=collections.defaultdict(int)
for x in rows:
 if x['codigo_comuna']:group[(x['codigo_comuna'],x['empresa_original'])]+=x['registros']
aggregates=[{'codigo_comuna':c,'empresa_original':op,'registros':n,'periodo_nominal':'2025-07'} for (c,op),n in sorted(group.items())]
q=out/'crm_estaciones_2025_07_cut_conciliado.csv'
with q.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(aggregates[0]),lineterminator='\n');w.writeheader();w.writerows(aggregates)
m={'source':u,'source_response_sha256':hashlib.sha256(r.content).hexdigest(),'method':'Exact normalized commune name and source region code matched against INE 2024; historic numerical codes preserved; unresolved names remain null. No coordinates used.','rows':len(aggregates),'records_total':58131,'records_valid_cut':sum(group.values()),'records_unassigned':58131-sum(group.values()),'communes':len({c for c,op in group}),'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest(),q.name:hashlib.sha256(q.read_bytes()).hexdigest()},'limitations':'Nominal period from layer name; records not unique physical sites or active stations.'}
(out/'crm_estaciones_2025_07_cut_conciliado.metadata.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('AUDIT',json.dumps(m,ensure_ascii=True),flush=True)
