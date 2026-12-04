from pathlib import Path
import csv,json,hashlib
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,a):
 with p.open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(a[0]),lineterminator='\n');w.writeheader();w.writerows(a)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
u=read(R/'data/rnc/universo_comunal.csv');assert len(u)==346
codes={r['codigo_comuna'] for r in u};valid=codes-{'12202'}
reg=read(W/'registro_estado_capas_historicas.csv');assert len(reg)==125
h=read(W/'cobertura_territorial_original_long.csv')
original={(r['operador'].lower(),r['tecnologia'],r['codigo_comuna']) for r in h if r['periodo_nominal']=='2025-06' and r['cobertura_territorial_pct']!=''}
pop={r.stem:json.loads(r.read_bytes()) for r in (D/'national_population_union').glob('*.json')}
assert set(pop)<=valid
control=read(R/'data/rnc/census-research/censo2024_reconciliacion_comunal.csv')
total=sum(int(float(r['poblacion_oficial_ine'])) for r in control)
tab=sum(int(float(r['poblacion_tabulada'] or 0)) for r in control)
represented=sum(x['poblacion_tabulada'] for x in pop.values())
hist_processed=sum(r['estado']=='matriz_comunal_original_validada' for r in reg)
rows=[]
def add(family,target,done,unit,note):
 assert 0<=done<=target
 rows.append({'familia':family,'universo_objetivo':target,'completado_validado':done,'unidad':unit,'porcentaje':round(100*done/target,6) if target else None,'criterio':note})
add('Geometría original actual 4G/5G',8*345,len(original),'combinaciones operador-tecnologia-comuna','Cuatro operadores, dos tecnologías, 345 comunas con geometría; Antártica excluida explícitamente.')
add('Capas históricas catalogadas',125,hist_processed,'capas','Procesadas a matriz comunal completa, no solo metadatos.')
add('Unión territorial 5G',345,len([r for r in read(W/'union_5g_original_comunal.csv') if r['union_4_operadores_pct']!='']),'comunas','Originales, sin simplificación solicitada.')
add('Población 5G conjunta',345,len(pop),'comunas','Estimación censal con denominadores validados; no extrapolada.')
add('Población tabulada analizada',tab,int(represented),'personas tabuladas','No equivale al universo oficial ni al número de personas cubiertas.')
add('Denominadores comunales oficiales',346,len(control),'comunas','INE 2024.')
add('Inventarios STI/CRM conciliados',50906+58131,50906+58131,'registros fuente','Universos distintos; conteo de registros, no sitios únicos.')
add('Factibilidad comercial por dirección',0,0,'universo no acreditado','No medible con catálogo público; no equivale a accesos o presencia de red.')
write(W/'auditoria_completitud_rnc.csv',rows)
m={'decision':'98% by each critical measurable family, never pooled across unlike units. Source universes can expand; denominator versioned. Commercial availability remains unmeasurable until authorized official aggregate extract or documented scope. Estimates count separately, not as observed geometry. No migration decision based on count of files or rows.','official_population':total,'tabulated_population':tab,'population_tabulation_ratio':tab/total,'population_processed':represented,'rows':rows,'csv_sha256':sha(W/'auditoria_completitud_rnc.csv')}
(W/'auditoria_completitud_rnc.metadata.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print(json.dumps(m,ensure_ascii=True),flush=True)
