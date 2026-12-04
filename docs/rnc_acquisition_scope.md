# Criterio de adquisición, acceso y completitud RNC

## Fuentes y límites
El objetivo es completar al menos el 98% de cada familia crítica cuantificable, con el denominador versionado y sin sumar unidades heterogéneas. El catálogo histórico completo no sustituye matrices geográficas calculadas. Las estimaciones de cobertura obtenidas del mapa público no sustituyen polígonos vectoriales originales.

- Resolución Exenta 2012/2024 y modificación 2171/2026 (publicada 27-11-2026): https://www.bcn.cl/leychile/navegar?idNorma=1230717
- Artículo 6: el portal ciudadano publica la existencia de oferta comercial fija y cobertura móvil comprometida por concesionario y tecnología al consultar una dirección; permite indicadores agregados sin individualización de usuarios.
- Artículos 7 y 8: resguardo de confidencialidad e identificación fundamentada de antecedentes cuya publicidad podría afectar derechos comerciales o seguridad de infraestructura crítica. La identificación no establece automáticamente reserva; se mantiene el procedimiento de la Ley 20.285.
- Disposición transitoria: instrucciones operativas por oficio circular dentro de 30 días de publicación.
- Portal público: https://rnc.subtel.gob.cl/
- Exportación cartográfica oficial documentada: https://developers.arcgis.com/rest/services-reference/enterprise/export-map/

Los scripts utilizan servicios públicos y consultas de solo lectura. Los productos publicados deben ser comunales o más agregados, sin datos personales, direcciones individuales, microdatos censales, trazados precisos, nodos ni coordenadas individuales. Los archivos temporales vectoriales de cobertura y censales permanecen locales; no deben publicarse íntegros. Revisar licencia y condiciones de reutilización antes de la publicación definitiva. No eludir CAPTCHA ni autenticación.

## Solicitud de acceso a información pública (borrador, no presentada)
Solicitar a SUBTEL, conforme Ley 20.285 y artículo 6 de la Resolución 2012/2024 modificada por 2171/2026, una versión pública agregada comunal de los indicadores del RNC, por fecha de corte, CUT, concesionario y tecnología:
- Número de manzanas o entidades con oferta comercial fija, universo de unidades consideradas y porcentaje, con reglas de supresión o agregación que impidan identificar suscriptores.
- Si puede entregarse en versión pública, hogares pasados y accesos agregados por comuna, diferenciando tecnología y período; en caso de restricciones, totales comunales o regionales de mayor agregación.
- Cobertura móvil comprometida agregada por comuna, concesionario y tecnología, y descripción del método, versión cartográfica y fechas.
- Diccionario, unidades, universo, criterios de supresión, nulos y reglas de comparabilidad.
- Archivos CSV/JSON o documentación de una API pública y condiciones de reutilización.
No solicitar direcciones, suscriptores, capacidad de nodos, detalles de infraestructura crítica ni información individual de usuarios. Pedir aplicación de divisibilidad y entrega parcial en caso de antecedentes sujetos a reserva. La solicitud no está enviada ni se presume concedida.

## Métodos de sustitución
La rasterización usa Export Map público, renderer de relleno sin contorno, transparencia 0, proyección equivalente EPSG:6933 y promedio de alfa/255 de píxeles dentro de cada comuna. Se conserva el tamaño del píxel, error relativo de área de la máscara, hash de respuesta y contraste contra Claro 5G original. El umbral de control 0,5 pp y máscara 1% es una regla de revisión, no intervalo de confianza; los resultados de otros operadores no están validados independientemente. No equiparar esta estimación con cobertura comercial. Las capas originales faltantes siguen pendientes.

El avance poblacional es una estimación por asignación uniforme dentro de unidades censales tabuladas, no medición oficial. No imputar unidades protegidas o fuera de universo.

## Recuperación vectorial PBF
Se probó el formato binario PBF documentado por Esri (https://github.com/Esri/arcgis-pbf/tree/main/proto/FeatureCollection). Las tres capas 4G pendientes y la referencia Claro 5G devuelven FeatureResult de un objeto poligonal, sin marca de transferencia truncada y con cuantización declarada de 0,0001 m en UTM 19S. Se reconstruyen los deltas por anillo, la orientación y los huecos, se reparan geometrías inválidas y se proyecta a EPSG:6933. La referencia Claro 5G coincide con las 345 áreas comunales calculadas anteriormente dentro de 0,000001 pp. Los archivos PBF permanecen locales, y las matrices se publican solo después de validar su integridad. PBF cuantizado es geometría vectorial de fuente, no estimación raster ni copia exacta de los vértices GeoJSON. No se presume que todas las otras capas reproduzcan el mismo error.

## Población por operador
Se completaron 345 comunas para los cuatro operadores 5G: 1.380 combinaciones, 68 agregados regionales/nacionales, 18.226.208 personas tabuladas y 7.540.110 viviendas particulares por operador. Las estimaciones de asignación uniforme no son medidas directas de cobertura. El universo oficial de Antártica (60 personas) se mantiene separado sin geometría. No sumar operadores; la unión efectiva se calcula de forma independiente.

## Cierre del universo territorial 4G/5G nominal junio 2025
Las ocho combinaciones operador-tecnología tienen matrices comunales completas: 1.725 valores de respuestas vectoriales originales sin simplificación solicitada y 1.035 valores de respuesta vectorial PBF cuantizada (Entel, Movistar y WOM 4G). Las ocho filas de Antártica permanecen nulas. No se utiliza raster en la matriz principal; sus 1.035 estimaciones se conservan como control independiente. La recuperación PBF no equivale a recuperar el GeoJSON original. Los controles de superficie fuente se hicieron en Web Mercator, no se interpretan como kilómetros cuadrados terrestres. Las tres capas cuantizadas superaron los controles de integridad, asignación de anillos y área. El error absoluto medio raster/PBF fue 0,006390 pp Entel, 0,007009 pp Movistar y 0,010198 pp WOM; son diferencias entre representaciones de la fuente, no intervalos de confianza.

## Nuevas matrices complementarias
Se añadieron 136 agregados regionales/nacionales y 1.384 comparaciones comunales por operador, conservando método de cada tecnología, además de 4.152 filas históricas de 12 capas identificadas por servicio/capa/CUT. Se añadieron 112 perfiles multidimensionales de siete capas fijas (438.885 registros fuente no únicos), sin individualizar infraestructura ni inferir factibilidad comercial.

## Procesamiento pendiente
El cruce poblacional 4G reutiliza el censo local y procesa por operador y unión, sin extrapolar. El lote histórico independiente en GitHub Actions (run 47353871073) intenta recuperar hasta 30 capas originales en dos trabajadores, conserva fallos separados y no modifica main. Los resultados pendientes no se incluyen en la completitud. No se ha presentado solicitud formal de información comercial.
