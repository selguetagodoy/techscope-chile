from pathlib import Path
import csv,json,hashlib,collections,shutil,subprocess,math,datetime
import openpyxl
D=Path(__file__).parent;R=D/'techscope-census-research';U=D/'connectivity-upstream'
out=R/'data/rnc/research-warehouse';out.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,rows):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
codes={r['codigo_comuna']:r for r in read(R/'data/rnc/universo_comunal.csv')}
assert len(codes)==346
crm=D/'crm_july25_groups.json';j=json.loads(crm.read_bytes());a=[x['attributes'] for x in j['features']]
assert len(a)==1526 and sum(x['n'] for x in a)==58131
rows=[]
for x in a:
 try:c=str(int(x['cod_ine'])).zfill(5)
 except (TypeError,ValueError):c=''
 valid=c in codes
 rows.append({'codigo_comuna':c if valid else None,'codigo_ine_original':x['cod_ine'],'empresa_original':x['empresa'],'registros':x['n'],'periodo_nominal':'2025-07','estado':'cut_valido' if valid else 'sin_cut_validado'})
assert len(rows)==len({(x['codigo_ine_original'],x['empresa_original']) for x in rows})
p=out/'crm_estaciones_2025_07_comuna_empresa.csv';write(p,rows)
meta={'source':'https://licancabur.subtel.gob.cl/server/rest/services/Estaciones_CRM_Julio2025_dpa/MapServer/0','source_response_sha256':sha(crm),'csv_sha256':sha(p),'rows':len(rows),'records_total':sum(x['registros'] for x in rows),'records_valid_cut':sum(x['registros'] for x in rows if x['codigo_comuna']),'records_unassigned':sum(x['registros'] for x in rows if not x['codigo_comuna']),'communes_with_records':len({x['codigo_comuna'] for x in rows if x['codigo_comuna']}),'companies_original':sorted({x['empresa_original'] or '' for x in rows}),'limitations':'Nominal date from layer name, not independently verified. Records not unique sites, active base stations, spectrum or commercial coverage. Do not sum with other station inventories.'}
(out/'crm_estaciones_2025_07_comuna_empresa.metadata.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('CRM',json.dumps(meta,ensure_ascii=True),flush=True)
for n in ['redes_fijas_perfil_publico.csv','redes_fijas_perfil_publico.metadata.json']:
 shutil.copyfile(D/n,out/n)
# Preserve all available SIET variables as published. No normalization of source labels except CUT.
book=D/'Resultados_SIET-Chile_04Dic2025.xlsx';w=openpyxl.load_workbook(book,read_only=True,data_only=True)
for sheet,name,key in [('SIET-Chile_LB_Comunal','siet_2025_variables_comunales.csv','COD_COM'),('SIET-Chile_LB_Provincial','siet_2025_variables_provinciales.csv','COD_PROV')]:
 a=list(w[sheet].values);head=list(a[0]);assert len(head)==len(set(head))
 rows=[]
 for v in a[1:]:
  if all(x is None for x in v):continue
  r=dict(zip(head,v));r[key]=str(int(r[key])).zfill(5 if key=='COD_COM' else 3)
  rows.append(r)
 assert len(rows)==(345 if key=='COD_COM' else 56) and len({r[key] for r in rows})==len(rows)
 if key=='COD_COM':assert set(codes)-{r[key] for r in rows}=={'12202'}
 write(out/name,rows);print('SIET',sheet,len(rows),len(head),flush=True)
a=list(w['DESCRIPCIÓN'].values)
# The dictionary has merged header cells; preserve every cell position without assuming a heading.
desc=[{'fila_original':i+1,**{f'columna_{k+1}':v for k,v in enumerate(row)}} for i,row in enumerate(a) if any(v is not None for v in row)]
write(out/'siet_2025_diccionario_original.csv',desc)
(out/'siet_2025.metadata.json').write_bytes((json.dumps({'source':'https://www.siet-chile.cl/descargables/','workbook_url':'https://www.siet-chile.cl/wp-content/uploads/2026/02/Resultados_SIET-Chile_04Dic2025-1.xlsx?ver=1790088400','workbook_sha256':sha(book),'edition':'2025-12-04','notes':'Source includes indicators with heterogeneous reference years, as documented in original dictionary. Blank and Sin datos preserved. Antartica not in communal table.'},ensure_ascii=False,indent=2)+'\n').encode('utf8'))
# Catalog existing upstream assets without republishing or double counting.
rev=subprocess.check_output(['git','-C',str(U),'rev-parse','HEAD'],text=True).strip()
dirs=['fixed_access_infrastructure','fixed_infrastructure_2026','mobile_coverage_2025','subtel_sector_series','subtel_longitudinal','subtel_sector_2026','communal_master','ookla','affordability']
items=[]
for dr in dirs:
 for p in sorted((U/'data'/dr).rglob('*')):
  if p.suffix.lower() not in ('.csv','.json') or not p.is_file():continue
  r={'repositorio':'selguetagodoy/Chile-Digital-Inclusion','revision':rev,'ruta':p.relative_to(U).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p),'filas_csv':None,'columnas_csv':None}
  if p.suffix.lower()=='.csv':
   with p.open(encoding='utf-8-sig',newline='') as f:
    rd=csv.reader(f);head=next(rd,[]);n=sum(1 for row in rd if row);r.update(filas_csv=n,columnas_csv=len(head))
  items.append(r)
write(out/'catalogo_fuentes_upstream.csv',items);print('UPSTREAM',len(items),rev,flush=True)
# Copy actual commune linework for six source layers, alongside original QA and explicit provenance.
updir=U/'data/fixed_access_infrastructure'
for n in ['commune_operator_linework.csv','commune_fixed_access_linework.csv','spatial_assignment_coverage.csv','presence_query_qa.csv','service_catalog.csv']:
 shutil.copyfile(updir/n,out/('upstream_'+n))
# Manifest includes each preserved file; no assumption of common period.
m={'datasets':[],'upstream_revision':rev,'notes':'Research warehouse only. Do not join without grain, period and source checks. No microdata or individual coordinates. The upstream catalog points to already published files; copied linework retains original methodology.'}
for p in sorted(out.glob('*')):
 if p.is_file() and p.name!='manifest.json':
  x={'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p)}
  if p.suffix=='.csv':x['rows']=len(read(p))
  m['datasets'].append(x)
(out/'manifest.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('WAREHOUSE',len(m['datasets']),flush=True)
