from pathlib import Path
import csv,json,hashlib,collections
D=Path(__file__).parent
source=json.loads((D/'census_tabulation_diagnostics.json').read_text())
u=list(csv.DictReader((D/'universo_346_comunas.csv').open(encoding='utf-8-sig')))
assert len(u)==346 and len({r['codigo_comuna'] for r in u})==346
g=collections.defaultdict(list)
for x in source:g[str(x['CUT']).zfill(5)].append(x)
assert len(g)==345
assert set(g)<={x['codigo_comuna'] for x in u}
assert sum(x['n_features'] for x in source)==244756
rows=[]
for a in u:
 c=a['codigo_comuna']; v=g.get(c,[]); valid=[x for x in v if x['MZ_BASE_CENSO']==1]
 r={'codigo_comuna':c,'comuna':a['comuna'],'region':a['region'],'unidades_geograficas':sum(x['n_features'] for x in v) if v else None,'unidades_tabuladas':sum(x['n_features'] for x in valid) if v else None,'poblacion_tabulada':sum(x['pop'] or 0 for x in valid) if valid else None,'viviendas_tabuladas':sum(x['viv'] or 0 for x in valid) if valid else None,'estado':'universo_parcial_no_conciliado_ine' if v else 'sin_registros'}
 rows.append(r)
assert sum(x['poblacion_tabulada'] or 0 for x in rows)==18226208
out=D/'censo2024_control_universo.csv'
with out.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
meta={'source':'https://services.arcgis.com/r7t1P5pnkoOLRdhr/arcgis/rest/services/Microdatos_Censo_2024/FeatureServer','source_attribution':'Esri Chile, derived from INE Censo 2024','source_item':'https://www.arcgis.com/home/item.html?id=6c9f3872948445538dc93edd4825d6b5','official_reference':'https://www.bcn.cl/siit/reportescomunales/comunas_v.html?idcom=8','official_population':18480432,'observed_population':18226208,'representation_ratio':18226208/18480432,'total_features':244756,'tabulated_features':196647,'communes_with_records':345,'missing_communes':['12202'],'flags':'MZ_BASE_CENSO=1 only for tabulated totals','limitations':'Not a replacement for official population totals. No reconciliation of cross-layer IDs nationwide yet; difference is not attributed to any cause. Only aggregate commune counts; no raw microdata or geometries. Reuse license not established.','csv_sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
(D/'censo2024_control_universo.metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('VALIDATED',len(rows),meta['representation_ratio'],meta['csv_sha256'])
