from pathlib import Path
import csv,json,requests,hashlib,math
d=Path(__file__).parent
base='https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/CENSO2024_V2_gdb/FeatureServer/0'
fields='CUT,COMUNA,Ind_001_TViv,Ind_002_THog,Ind_005_TPob'
r=requests.get(base+'/query',params={'where':'1=1','outFields':fields,'returnGeometry':'false','orderByFields':'CUT ASC','f':'json'},timeout=45);r.raise_for_status();j=r.json()
assert len(j['features'])==346 and not j.get('exceededTransferLimit')
data={str(x['attributes']['CUT']).zfill(5):x['attributes'] for x in j['features']}
assert len(data)==346
with (d/'censo2024_control_universo.csv').open(encoding='utf8') as f: rows=list(csv.DictReader(f))
assert set(data)=={x['codigo_comuna'] for x in rows}
for row in rows:
 a=data[row['codigo_comuna']]
 for field,k in [('Ind_005_TPob','poblacion'),('Ind_001_TViv','viviendas'),('Ind_002_THog','hogares')]:
  value=a[field];assert isinstance(value,int) and value>=0
  row[k+'_oficial_ine']=value
 for k in ('poblacion','viviendas'):
  observed=row[k+'_tabulada' if k=='poblacion' else 'viviendas_tabuladas']
  official=row[k+'_oficial_ine']
  row[k+'_diferencia']=official-int(observed) if observed else None
  row[k+'_representacion_pct']=round(100*int(observed)/official,6) if observed and official else None
assert sum(x['poblacion_oficial_ine'] for x in rows)==18480432
p=d/'censo2024_reconciliacion_comunal.csv'
with p.open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
meta={'source':base,'source_item':'https://www.arcgis.com/home/item.html?id=d93e7edbe70f4eecb42c457221c7a73c','dashboard':'https://ine-chile.maps.arcgis.com/apps/dashboards/8371bf98e20546b6805bbcce2381c987','source_response_sha256':hashlib.sha256(r.content).hexdigest(),'output_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':346,'population_total':sum(x['poblacion_oficial_ine'] for x in rows),'housing_total':sum(x['viviendas_oficial_ine'] for x in rows),'households_total':sum(x['hogares_oficial_ine'] for x in rows),'observed_population':sum(int(x['poblacion_tabulada'] or 0) for x in rows),'observed_housing':sum(int(x['viviendas_tabuladas'] or 0) for x in rows),'population_excess_communes':sum(x['poblacion_diferencia'] is not None and x['poblacion_diferencia']<0 for x in rows),'housing_excess_communes':sum(x['viviendas_diferencia'] is not None and x['viviendas_diferencia']<0 for x in rows),'source_note':'INE dashboard primary municipal totals. Esri Chile tabulated counts are not independently confirmed as disjoint; ratios above 100 require investigation. Missing values retained. No data reconstruction.'}
(d/'censo2024_reconciliacion_comunal.metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(meta,ensure_ascii=False),flush=True)
for k in ('poblacion','viviendas'):
 key=k+'_representacion_pct'
 print(k,'below95',sum(x[key] is not None and x[key]<95 for x in rows),'below90',sum(x[key] is not None and x[key]<90 for x in rows),'over100',sum(x[key] is not None and x[key]>100 for x in rows))
 print('lowest',[(x['codigo_comuna'],x['comuna'],x[key]) for x in sorted((r for r in rows if r[key] is not None),key=lambda r:r[key])[:10]])
 print('highest',[(x['codigo_comuna'],x['comuna'],x[key]) for x in sorted((r for r in rows if r[key] is not None),key=lambda r:-r[key])[:5]])
