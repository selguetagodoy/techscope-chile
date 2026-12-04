# Cobertura territorial y diversidad de empresas — investigación preliminar

## Datos
- `data/rnc/diversidad_empresas_comunal.csv`: 346 CUT, con 345 comunas con al menos una empresa identificada en la unión nominal de los registros de accesos. 
- Las columnas de manzanas y entidades cuentan nombres originales de empresa distintos con accesos mayores que cero. La unión cuenta nombres distintos, no suma ambos universos.
- 318 comunas con empresas reportadas en manzanas; 318 en entidades; 345 en la unión. Once comunas tienen un único nombre reportado en la unión. El máximo observado es 11.
- No se homologaron grupos económicos, redes mayoristas ni marcas. El indicador NO es participación de mercado, número de proveedores disponibles, monopolio ni disponibilidad comercial. Período de accesos no acreditado.
- Las columnas SIET corresponden a 2024. 345 comunas con datos. Los promedios simples por PNDR: urbana (84) 85.1931% 5G; mixta (76) 70.2811%; rural (185) 48.2650%. 99 comunas con cobertura 5G de viviendas inferior a 50%, nueve con cero reportado. No ponderado por viviendas. No inferir ausencia actual del servicio.
- Antártica (12202): nulos. Licencia específica no acreditada.

## Procesamiento espacial
`scripts/rnc_territorial_coverage.py` consulta únicamente servicios públicos de lectura de ArcGIS y procesa una capa por ejecución. Cartografía fijada al commit 70649a86311823beb6b5186042768a3569d852cc de Chile-Digital-Inclusion. Las geometrías se proyectan a EPSG:6933 antes de intersectar; se validan los 346 CUT, 345 límites geométricos, superficies y porcentajes. La salida es agregada por comuna y operador, sin publicar geometrías originales.
Workflow `.github/workflows/rnc-territorial-research.yml`: 8 combinaciones, 2 trabajos concurrentes, simplificación solicitada de 0.001 grados, salida CSV y JSON con hashes y URL por capa. Fecha junio de 2025 nominal, no verificación de vigencia. No confundir área cubierta con cobertura de viviendas. No se publica automáticamente en producción.
La primera corrida detectó un exceso numérico por reproyección posterior a la intersección; se corrigió el orden de las operaciones y se requiere nueva validación.
