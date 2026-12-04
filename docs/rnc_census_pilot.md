# Piloto Censo 2024 × cobertura móvil

## Alcance y fuentes
Investigación experimental, no indicador oficial. Cartografía/atributos públicos republicados por Esri Chile: https://www.arcgis.com/home/item.html?id=6c9f3872948445538dc93edd4825d6b5 (capas 0 y 1). INE: https://censo2024.ine.gob.cl/ine-publica-bases-de-datos-a-nivel-de-manzana-y-cartografia-del-censo-de-poblacion-y-vivienda-2024/. Capa Claro 5G: https://licancabur.subtel.gob.cl/server/rest/services/Claro_5G_jun25_RNC/MapServer/0. Fecha nominal junio 2025, alcance y vigencia no acreditados. No publicar polígonos ni datos subcomunales.

## Control del universo
244756 registros de geometría, 196647 con MZ_BASE_CENSO=1. Suma de las dos capas tabuladas: 18226208 personas y 7540110 viviendas reportadas, 345 comunas. Referencia oficial nacional: 18480432 personas. Diferencia 254224 personas (1,38%). Es una comparación provisional, no una verificación nacional de unicidad entre capas ni una identificación causal de la diferencia. No imputar valores ni reconstruir información protegida.

## Piloto
Población oficial según INE en BCN: Santiago 438856, Colchane 790, Alto Biobío 6016. Denominadores de la muestra geométrica: 432081, 665 y 5946. La cobertura por superficie de polígonos censales supone distribución uniforme dentro de cada unidad. Escenarios geométricos de inclusión total y parcial, sin interpretación como intervalo estadístico. Un resultado cero sólo denota ausencia de intersección positiva en esta capa. La población no representada queda fuera del cálculo; no extrapolar al universo completo.

Referencias BCN:
- https://www.bcn.cl/siit/reportescomunales/comunas_v.html?idcom=8
- https://www.bcn.cl/siit/reportescomunales/comunas_v.html?idcom=1403
- https://www.bcn.cl/siit/reportescomunales/comunas_v.html?anno=2025&idcom=8314

## Reproducción
Los scripts esperan un directorio de trabajo con universo_346_comunas.csv (equivale a data/rnc/universo_comunal.csv de TechScope) y el polígono Claro_5G_jun25_RNC.geojson recuperado directamente de la consulta pública de la fuente. Ejecutar census_tabulation_diagnostics.py, consolidate_census_diagnostics.py y pilot_census_coverage.py desde una copia de trabajo de estos scripts con los insumos en su mismo directorio. Dependencias requests, shapely, pyproj. La extracción limita lotes a 250, contrasta identificadores, mantiene unidades no tabuladas excluidas y realiza reintentos acotados. Los scripts no cargan datos al sitio de producción.

Pendiente: fuente primaria nacional con denominadores homogéneos, unicidad entre capas, sensibilidad a las geometrías de cobertura y comparación con SIET. Licencia de reutilización específica no acreditada. No usar para disponibilidad comercial o inferencias individuales.
