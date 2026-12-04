from pathlib import Path
import csv,json,hashlib
D=Path.home()/'Downloads'/'RNC-Chile';R=D/'techscope-census-research';out=R/'data/rnc/research-warehouse'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
rows=[]
for p in [R/'data/rnc/rnc-fixed/historico_rnc_2016_2022_catalogo.csv',R/'data/rnc/rnc-fixed/catalogo_cobertura_historica_dic2023.csv']:
 for r in read(p):
  period=r['periodo_nominal'];name=r['nombre'];layer=r['capa']
  recovered=(period=='2022-12' and layer in ('37','41')) or (period=='2023-12' and layer in ('41','44'))
  rows.append({'periodo_nominal':period,'servicio':r['servicio'],'capa':layer,'nombre':name,'url':r['url'],'estado':'matriz_comunal_original_validada' if recovered else 'catalogada_no_procesada'})
assert len(rows)==125 and len({(r['servicio'],r['capa']) for r in rows})==125
p=out/'registro_estado_capas_historicas.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
m=json.loads((out/'manifest.json').read_bytes());m['datasets']=[x for x in m['datasets'] if x['file']!=p.name]
m['datasets'].append({'file':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':len(rows)})
m['datasets'].sort(key=lambda x:x['file'])
(out/'manifest.json').write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
doc=R/'docs/rnc_research_warehouse.md';s=doc.read_text(encoding='utf8')
s=s.replace('Historical original geometry: WOM 5G December 2022, 346 rows, 313 positive commune intersections; source scope and completeness not homologated with other periods.','Historical original geometry: WOM 5G December 2022 (313 positive communes), Movistar 5G December 2022 (333) and December 2023 (337); each includes 346 rows. Together with existing WOM 2023 and current 2025 layers, the warehouse has nine complete original layer/period/operator series. Source scope and completeness not homologated.')
s=s.replace('combines seven complete original layer/period/operator series (plus additional completed historical layers if present at snapshot build)','combines nine complete original layer/period/operator series')
s=s.replace('historical Movistar 2022/2023 and Entel 2022/2023 remain pending','historical Entel 2022/2023 and other catalogued layers remain pending')
s += '\n## Expanded station inventories\nThe CRM source field caes_perio confirms July 2025. The technology field tite_cod reports 2G/3G/4G/5G. 58,131 records reconcile to 4,249 commune/company/technology groups. STI April–May 2024 is nominal from layer name; all 50,906 records reconcile to 4,632 groups. The combined long table contains 8,881 groups across two non-homologated inventories. The source code profiles preserve original labels without inventing a codebook. The historical registry lists 125 layer references and explicitly identifies four fully processed historical layers.\n'
doc.write_bytes(s.encode('utf8'))
print('HISTORICAL',len(rows),'processed',sum(r['estado']=='matriz_comunal_original_validada' for r in rows),'files',len(m['datasets']),'rows',sum(x.get('rows',0) for x in m['datasets']))
