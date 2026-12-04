from pathlib import Path
import csv,json,hashlib
D=Path(__file__).parent;R=D/'techscope-census-research';W=R/'data/rnc/research-warehouse'
p=R/'docs/rnc_acquisition_scope.md';s=p.read_text(encoding='utf8')
heading='\n## Cierre del universo territorial 4G/5G nominal junio 2025\n'
s=s.split(heading)[0]+heading
s+='Las ocho combinaciones operador-tecnología tienen matrices comunales completas: 1.725 valores de respuestas vectoriales originales sin simplificación solicitada y 1.035 valores de respuesta vectorial PBF cuantizada (Entel, Movistar y WOM 4G). Las ocho filas de Antártica permanecen nulas. No se utiliza raster en la matriz principal; sus 1.035 estimaciones se conservan como control independiente. La recuperación PBF no equivale a recuperar el GeoJSON original. Los controles de superficie fuente se hicieron en Web Mercator, no se interpretan como kilómetros cuadrados terrestres. Las tres capas cuantizadas superaron los controles de integridad, asignación de anillos y área. El error absoluto medio raster/PBF fue 0,006390 pp Entel, 0,007009 pp Movistar y 0,010198 pp WOM; son diferencias entre representaciones de la fuente, no intervalos de confianza.\n'
s+='\n## Nuevas matrices complementarias\nSe añadieron 136 agregados regionales/nacionales y 1.384 comparaciones comunales por operador, conservando método de cada tecnología, además de 4.152 filas históricas de 12 capas identificadas por servicio/capa/CUT. Se añadieron 112 perfiles multidimensionales de siete capas fijas (438.885 registros fuente no únicos), sin individualizar infraestructura ni inferir factibilidad comercial.\n'
s+='\n## Procesamiento pendiente\nEl cruce poblacional 4G reutiliza el censo local y procesa por operador y unión, sin extrapolar. El lote histórico independiente en GitHub Actions (run 47353871073) intenta recuperar hasta 30 capas originales en dos trabajadores, conserva fallos separados y no modifica main. Los resultados pendientes no se incluyen en la completitud. No se ha presentado solicitud formal de información comercial.\n'
p.write_bytes(s.encode('utf8'))
a=list(csv.DictReader((W/'cobertura_actual_4g_5g_matriz_completa.csv').open(encoding='utf8')))
assert len(a)==2768 and len({(x['codigo_comuna'],x['operador'],x['tecnologia']) for x in a})==2768
from collections import Counter
c=Counter(x['metodo'] for x in a);assert c['vector_original_sin_simplificacion_solicitada']==1725 and c['vector_pbf_cuantizado']==1035 and c['sin_dato']==8 and not c['estimacion_raster_export_map']
assert all(x['superficie_cubierta_pct']=='' if x['codigo_comuna']=='12202' else 0<=float(x['superficie_cubierta_pct'])<=100 for x in a)
print('VERIFIED CURRENT',dict(c),flush=True)
