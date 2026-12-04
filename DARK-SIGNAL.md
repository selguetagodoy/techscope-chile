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
