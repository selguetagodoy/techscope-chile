# Validación independiente — TechScope Dark Signal

Objetivo: auditar la rama de desarrollo `redesign/dark-signal-20261204` sin modificar main ni publicar. No asumir que las pruebas previas son suficientes. URL pública existente: https://selguetagodoy.github.io/techscope-chile/ (baseline, no preview de la rama). Repositorio: https://github.com/selguetagodoy/techscope-chile.

## Reproducción
Clonar repositorio, checkout de la rama y registrar SHA. Instalar Playwright y disponer de Chrome. Clonar https://github.com/selguetagodoy/Chile-Digital-Inclusion.git y fijar la referencia comprobada d371c94288ad5e5f40424fefa5abf6685dac9196 para comparación reproducible; una auditoría adicional puede usar main upstream, identificándolo por separado. Desde raíz, ejecutar con PYTHONPATH=src:
- python -m techscope.connectivity_integration --site site --source <directorio upstream>
- python -m techscope.search_discovery --site site
- python -m techscope.asset_versions --site site
- python -m techscope.link_audit --site site
- python tests/dark_signal_workspace_smoke.py
- python tests/dark_signal_explorer_smoke.py
- python tests/dark_signal_map_smoke.py
- python tests/dark_signal_comparison_smoke.py
- python tests/dark_signal_regulatory_smoke.py
- python tests/dark_signal_advanced_smoke.py
- python tests/dark_signal_responsive_smoke.py
- python -m unittest discover -s tests -p "test_*.py"

Los scripts anteriores usan Playwright y requieren Chrome; ciertos scripts previos usan rutas Windows o variables de entorno que pueden requerir adaptación local. Documentar cualquier adaptación. Para axe-core opcional de workspace, fijar TECHSCOPE_AXE_PATH a axe.min.js. Ejecutar los demás checks con servidor local efímero y verificar que el HTML servido corresponde a esta rama, no al sitio público.

## Criterios de aceptación
1. Comparar captura de portada con referencia visual Dark Signal aprobada (solicitarla si no está disponible). No confundir prototipo con captura real. Revisar jerarquía, tipografía, espaciado, navegación, tablas, gráficos y mapas.
2. Auditar rutas principales y observatorios en 1920/1440/1280/1024/768/430/390/360 px. Revisar también tema claro, estados de carga, vacíos, error, teclado y foco. WCAG 2.2 AA requiere comprobaciones manuales, no solo axe.
3. Verificar filtros, URL reproducibles, exportaciones y numeradores/denominadores: 346 comunas del universo vs 345 geometrías disponibles; registros 5G no equivalen a cobertura; OIV registros no equivalen a entidades únicas. Distinguir fechas de publicación/referencia, vigencia y estado de los actos. Validar muestras contra archivos y fuentes originales.
4. Contrastar datasets versionados contra baseline 59e8b7269289b175a1e087b6166021c1586d2754; no cambiar los datos como parte de un rediseño. Documentar cualquier diferencia posterior legítima.
5. Ejecutar Lighthouse en tres corridas aisladas por ruta, reportar mediana, LCP/CLS/TBT y SEO. Meta rendimiento >=90, LCP <=2.5 s, CLS <=0.1. No confundir TBT con INP real. Última medición del candidato: portada 81, Datos 80, Conectividad 69 en rendimiento. La meta no se cumple; comparar las rondas registradas y resolver esta condición antes de aprobar.
6. Comprobar SEO/AEO: canonicals, sitemap, metadatos, indexación, enlaces y generación futura. Verificar que el pipeline de publicación preserve la integración upstream y versión de assets.
7. Entregar informe de hallazgos P0/P1/P2 con ruta, pasos, evidencia, impacto, criterio de aprobación y corrección sugerida. Separar lo verificado de lo no comprobado. No efectuar merge, deploy ni cambios en producción. Si propones cambios, informar y dejarlos en rama separada de revisión.

Evidencias de implementación: DARK-SIGNAL.md y qa/dark-signal-iteration4.json. No declarar aceptación final hasta cerrar hallazgos críticos y verificar la referencia original.

## Candidato de cierre funcional
Consultar qa/dark-signal-iteration5.json. Verificar los Excel con openpyxl, las imágenes comparativas, el calendario térmico, el histograma y el GeoJSON exportado. No dar por aprobada una meta de rendimiento incumplida. Revisar el mandato original y la referencia visual antes de declarar 100 %.
