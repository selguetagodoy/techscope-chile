from pathlib import Path
import csv,json,hashlib,collections,unicodedata,math
D=Path(__file__).parent
def norm(s):return ''.join(c for c in unicodedata.normalize('NFD',str(s or '').casefold()) if unicodedata.category(c)!='Mn').strip()
def load(p):return json.loads(p.read_bytes())
u=list(csv.DictReader((D/'censo2024_reconciliacion_comunal.csv').open(encoding='utf8')))
index=collections.defaultdict(list)
for r in u:index[norm(r['comuna'])].append(r)
manual={'Conchal\ufffd':'Conchalí','Constituci\ufffdn':'Constitución','Conc\ufffdn':'Concón','Curic\ufffd':'Curicó','\ufffdu\ufffdoa':'Ñuñoa','Vi\ufffda del Mar':'Viña del Mar','Chill\ufffdn':'Chillán','Pe\ufffdaflor':'Peñaflor','Valpara\ufffdso':'Valparaíso','Copiap\ufffd':'Copiapó','Quilpu\ufffd':'Quilpué','Estaci\ufffdn Central':'Estación Central','Pe\ufffdalol\ufffdn':'Peñalolén','Puc\ufffdn':'Pucón','Concepci\ufffdn':'Concepción','Maip\ufffd':'Maipú','San Joaqu\ufffdn':'San Joaquín'}
raw=(D/'infraco_public_groups.json').read_bytes()
a=[x['attributes'] for x in json.loads(raw)['features']]
rows=[]
for r in a:
 name=r['f_comuna'];cands=index[norm(manual.get(name,name))]
 assert len(cands)==1,(name,cands)
 c=cands[0]
 rows.append({'codigo_comuna':c['codigo_comuna'],'comuna':c['comuna'],'region':c['region'],'tecnologia_original':r['f_tecnologi'],'registros_red':r['n'],'comuna_original':name,'region_original':r['f_regi_n'],'metodo_cut':'correspondencia_explicita' if name in manual else 'nombre_normalizado','periodo':'no_acreditado'})
assert len(rows)==99 and sum(r['registros_red'] for r in rows)==311419 and len({(r['codigo_comuna'],r['tecnologia_original']) for r in rows})==99
inv=load(D/'rnc_fixed_access_inventory.json')
hist=[{'servicio':x['service'],'capa':x['layer'],'nombre':x['name'],'tipo_geometria':x['geometry_type'],'registros_fuente':x['count'],'url':x['url'],'periodo_nominal':'2023-12'} for x in inv if x['service']=='Coberturas_dic_2023']
fixed=[{'servicio':x['service'],'capa':x['layer'],'nombre':x['name'],'tipo_geometria':x['geometry_type'],'registros_fuente':x['count'],'url':x['url'],'periodo_nominal':'no_acreditado'} for x in inv if x['service'].startswith(('Of468','Red_Acceso'))]
assert len(hist)==44
out=D/'rnc_research_expansion';out.mkdir(exist_ok=True)
files=[]
def save(name,rows):
 p=out/name
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 files.append({'path':name,'rows':len(rows),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
save('infraco_registros_gpon_comunal.csv',rows)
save('inventario_redes_fijas.csv',fixed)
save('catalogo_cobertura_historica_dic2023.csv',hist)
p=out/'manifest.json';p.write_bytes((json.dumps({'files':files,'infraco_source':'https://licancabur.subtel.gob.cl/server/rest/services/Of468_Infraco_RedAcceso/MapServer/0','infraco_source_response_sha256':hashlib.sha256(raw).hexdigest(),'infraco_total':311419,'communes':99,'manual_name_corrections':manual,'limitations':'Registros de segmentos, no longitud, hogares conectados, red activa ni factibilidad comercial. Ausencia de registros no prueba ausencia de infraestructura. Inventarios nacionales de capas no son sumables; pueden duplicarse. Catalogo historico no es serie de cobertura calculada.'},ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('VALIDATED',len(rows),sum(r['registros_red'] for r in rows),'HIST',len(hist),'FIXED',len(fixed))
