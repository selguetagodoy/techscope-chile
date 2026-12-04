# Atlas integrado de conectividad

La ruta pública sigue siendo /conectividad/. El módulo atlas-integrado cruza por CUT (cinco dígitos) los 346 denominadores oficiales INE, SIET 2024, accesos públicos SUBTEL, polígonos nominales junio 2025, y el maestro comunal Chile-Digital-Inclusion (Censo 2024, Ookla Q3 2026 y SUBTEL septiembre 2026). Se construye en cada despliegue; el manifiesto registra el hash exacto del maestro upstream y de cada descarga.

## Fuentes primarias y verificaciones
- INE, comuna: https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/CENSO2024_V2_gdb/FeatureServer/0
- INE, manzana-entidad: https://services5.arcgis.com/hUyD8u3TeZLKPe4T/ArcGIS/rest/services/Censo2024_v2/FeatureServer/5
- La capa primaria desagregada contiene 244756 registros, 345 CUT, 18226208 personas y 7540110 viviendas particulares tabuladas; estos totales por CUT coinciden con las capas republicadas por Esri Chile. El contraste con las viviendas censadas oficiales tiene un universo distinto (todas las viviendas frente a particulares); no es una tasa estricta de representación de viviendas.
- Auditoría Esri: 196647 identificadores (CUT, MANZENT) tabulados, sin duplicados internos o entre las dos capas, ni nulos. La unicidad de identificadores no prueba ausencia de superposición espacial.
- Antártica: denominador comunal oficial disponible; sin geometría ni cobertura en estas capas. Nulos preservados.
- No se imputan datos protegidos ni se publican microdatos ni geometrías subcomunales.

## Uso
Selección de indicador, región, búsqueda por nombre/CUT, ranking ascendente o descendente, mapa, ficha de cada comuna, exportación del conjunto filtrado, maestro completo, regional, diccionario y manifiestos.

Los indicadores porcentuales se distinguen de tasas que pueden superar 100. El promedio visible del atlas es simple, no ponderado. El resumen regional de hogares sin internet emplea la suma de hogares sin internet dividida por la suma de hogares con respuesta válida. Los promedios SIET regionales son simples y no deben leerse como cobertura regional de hogares.

## Piloto poblacional
Los resultados originales Claro 5G de tres comunas son experimentales; el piloto ampliado usa la capa primaria INE y una resolución nominal común de 0.001 grados para ocho capas. No inferir disponibilidad comercial, cobertura nacional de personas ni ausencia del servicio a partir de ceros. Las asignaciones por área y punto interior son escenarios, no intervalos de confianza. No mezclar geometrías originales y simplificadas en un ranking. El script ampliado conserva únicamente agregados comunales para publicación y guarda localmente los insumos temporales.

## Reproducción
Los scripts de investigación se ejecutan en un directorio de trabajo separado con los insumos declarados y dependencias requests, shapely, pyproj. Los scripts no se ejecutan automáticamente durante Pages; Pages sólo genera el atlas con fuentes agregadas versionadas y valida hashes y universos. Verificar los términos de reutilización de cada proveedor.

## Auditoría de sensibilidad
Seis comunas, mismo universo censal primario y capa Claro 5G original frente a simplificada: en Santiago, 56,390729% frente a 99,999740% por asignación de área (+43,609011 puntos porcentuales). El efecto no es uniforme. La versión simplificada no es adecuada para publicar estimaciones poblacionales definitivas. Los resultados y hashes se conservan en census_sensitivity.csv/json. La estimación original sigue siendo experimental, no oficial.
