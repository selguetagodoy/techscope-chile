# Dark Signal — primera iteración
Base: 59e8b7269289b175a1e087b6166021c1586d2754
Rama: redesign/dark-signal-20261204. No merge a main.
- Inventario: 2028 archivos versionados; 1448 HTML, 151 JSON, 134 Python, 54 CSV, 7 workflows. 30 capturas locales de referencia de rutas principales.
- Cambios: tokens y estilos compartidos, tema oscuro por defecto conservando modo claro, hero, llamadas a acción, pulso y serie 5G generados desde fuentes existentes. El generador editorial incorpora los nuevos componentes sin modificar la ingesta. La cartografía de portada conserva Natural Earth.
- Evidencia local: C:/Users/sebas/techscope-dark-signal-evidence (baseline-inventory.json, dark-signal-qa.json, before-*.png, after-*.png).
- Pruebas de carga Chrome: 24 combinaciones ruta/viewport; HTTP 200, sin overflow horizontal ni excepciones pageerror detectadas. No equivalen a pruebas funcionales completas ni auditoría WCAG.
- Hashes de JSON/CSV/GeoJSON/TopoJSON/PDF comparados con base: sin cambios.
- Pendientes: revisión visual contra imagen de referencia (no adjunta en esta conversación), fuentes Space Grotesk/Geist/IBM Plex Mono autoalojadas, Explorer completo, conectividad integrada por workflow, accesibilidad manual/axe, Lighthouse, funcionalidades, filtros, mapas, descargas y validación de todos los módulos. No aprobar producción.
- Rollback: descartar esta rama; main sigue intacta. Si se integra en el futuro, revertir el commit de merge después de revisar las actualizaciones concurrentes.

- Segunda prueba: servidor en puerto efimero, igualdad byte a byte HTML local/servido, 24 casos verificados, 8 resoluciones de portada con tema oscuro, hero definitivo y 3 KPIs; sin overflow ni pageerror. Evidencia: dark-signal-qa-verified.json y verified-after-*.png. Se corrigieron las funciones JS que sobrescribian el hero y CTA. La primera evidencia de navegador queda reemplazada por la segunda.

## Iteración 2 — Explorer, conectividad, radar, agenda y accesibilidad
- Data Explorer: línea, barras y tabla; período e indicador reproducibles vía URL; JSON/CSV filtrados; SVG/PNG para la vista de línea; ficha metodológica con ausencia explícita de metadatos; fuentes existentes preservadas.
- Radar: vistas fichas y tabla compacta con fecha, documento, organismo, tipo, estado, revisión y fuente; conserva paginación, filtros y CSV.
- Agenda: corrección de navegación mensual anterior/siguiente; vistas existentes conservadas.
- Conectividad: estilos Dark Signal aplicados en generador nativo, sin intervenir cálculos, geometrías ni datos. Upstream probado d371c94288ad5e5f40424fefa5abf6685dac9196; 47 recursos validados y smoke existente aprobado a 390/1440 px. Navegación/CTA adaptadas al hero estático.
- Tipografía: Space Grotesk, Geist e IBM Plex Mono locales, 8 archivos WOFF2 y licencias OFL originales; carga comprobada en navegador.
- Pruebas funcionales Explorer y radar/agenda: 390 y 1440 px aprobadas. Nuevos scripts en tests/dark_signal_explorer_smoke.py y tests/dark_signal_regulatory_smoke.py (el primero verifica explícitamente el corte 2026-09).
- axe-core 4.10.3: cero tipos de infracciones detectados en el estado móvil evaluado de portada, datos, radar, agenda y conectividad. No equivale a certificación WCAG ni auditoría manual.
- Lighthouse móvil de laboratorio local: portada 71/100/100/100, datos 79/100/100/100, conectividad 67/100/100/100 (rendimiento/accesibilidad/buenas prácticas/SEO). LCP 2.60s/2.86s/2.06s; CLS 0/0.111/0; TBT 901/356/5057 ms. Mediciones iniciales, no CrUX ni INP real; metas de rendimiento pendientes.
- Evidencia local: explorer-functional-qa.json, ds-regulatory-qa.json, axe-dark-*.json, lighthouse-mobile-*.json y capturas, dentro de techscope-dark-signal-evidence. El build generado se conserva como vista previa local, no se versionan los archivos de datos generados.
- Pendientes: optimización del rendimiento, pruebas visuales manuales, gráficos avanzados y comparaciones, filtros territoriales adicionales, auditoría de todos los observatorios y refinamiento editorial. No autorizar producción.
