from pathlib import Path
import csv,json,hashlib,shutil
D=Path.home()/'Downloads'/'RNC-Chile';R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=W/'manifest.json';m=json.loads(p.read_bytes());entries={x['file']:x for x in m['datasets']}
for stem in ['union_5g_original_comunal','piloto_union_5g_poblacion']:
 a=D/(stem+'.csv');b=D/(stem+'.metadata.json')
 if not a.exists() or not b.exists():continue
 j=json.loads(b.read_bytes());rows=read(a)
 assert sha(a)==j['csv_sha256'] and len(rows)==j['rows']
 for f in (a,b):
  shutil.copyfile(f,W/f.name)
  entries[f.name]={'file':f.name,'bytes':f.stat().st_size,'sha256':sha(f)}
  if f.suffix=='.csv':entries[f.name]['rows']=len(rows)
 print('IMPORTED',stem,len(rows),flush=True)
m['datasets']=sorted(entries.values(),key=lambda x:x['file']);p.write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
doc=R/'docs/rnc_research_warehouse.md';s=doc.read_text(encoding='utf8')
heading='\n## Actualización de geometrías históricas y superposición\n'
s=s.split(heading)[0]+heading
reg=read(W/'registro_estado_capas_historicas.csv');n=sum(r['estado']=='matriz_comunal_original_validada' for r in reg)
a=read(W/'cobertura_territorial_original_long.csv');s+=f'La matriz longitudinal contiene {len(a)} registros de {len(a)//346} combinaciones originales; {n} capas históricas de 125 ya se procesaron. Se incorpora Movistar 2G diciembre 2022, con 318 comunas de intersección positiva. La ausencia de una capa histórica procesada no equivale a ausencia de servicio.\n'
if 'union_5g_original_comunal.csv' in entries:s+='La unión e intersección territorial de las cuatro capas originales 5G usa EPSG:6933, recortes comunales y validación de áreas individuales. No equivale a cobertura comercial ni poblacional.\n'
if 'piloto_union_5g_poblacion.csv' in entries:s+='El piloto de población estima la cobertura de al menos una de las cuatro capas en 24 comunas no aleatorias, sin extrapolar al universo nacional.\n'
doc.write_bytes(s.encode('utf8'))
print('WAREHOUSE',len(entries),sum(r.get('rows',0) for r in entries.values()),flush=True)
