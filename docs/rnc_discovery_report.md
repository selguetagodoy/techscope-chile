# RNC: auditoría de fuentes públicas (2026-12-03, Chile)

Estado: investigación, no desplegar. Las consultas independientes de ArcGIS no usan el flujo protegido por CAPTCHA del portal ciudadano.

## Resultados comprobados
- Catálogo raíz de Licancabur: 361 entradas REST, con duplicación FeatureServer/MapServer.
- Ocho servicios {Claro,Entel,Movistar,Wom}_{4G,5G}_jun25_RNC/MapServer/0: geometría esriGeometryPolygon, Query habilitado, conteo 1 por capa. Junio 2025 es fecha nominal del nombre, no una confirmación de vigencia del portal.
- Las capas móviles nov2025 inspeccionadas son puntos de infraestructura, no cobertura.
- Of214_Accesos_Manzanas: 474398 filas, 2644 grupos originales, 2643 grupos CUT validados, 17459 filas sin código asignable.
- Of214_Accesos_Entidades: 35613 filas, 1559 grupos originales, 1558 grupos CUT validados, 18597 filas sin código asignable.
- La suma de conteos por grupo concilia exactamente cada fuente. Las dos fuentes deben permanecer separadas hasta validar su universo y período.
- DPA_2019: 346 códigos CUT oficiales en el servicio; unión de datos asignados de accesos: 345 comunas, falta Antártica (12202).
- La fecha de referencia y derechos de reutilización de los accesos no quedaron acreditados en los metadatos consultados.
- Claro 5G: GeoJSON completo (sin parámetro de simplificación), MultiPolygon, 10036701 bytes, SHA-256 3213e8823205f8ded0cd3f65d445f2e1f063520916db714c7bb6c8eb3ecfbaef.
- DPA GeoJSON desde Licancabur devolvió HTTP 500 en la descarga conjunta. Existe geo/chile_communes.geojson en Chile-Digital-Inclusion; se descargó para su validación posterior.

## Fuentes
- https://rnc.subtel.gob.cl/
- https://licancabur.subtel.gob.cl/server/rest/services?f=json
- https://licancabur.subtel.gob.cl/server/rest/services/Of214_Accesos_Manzanas/MapServer/0
- https://licancabur.subtel.gob.cl/server/rest/services/Of214_Accesos_Entidades/MapServer/0
- https://licancabur.subtel.gob.cl/server/rest/services/DPA_2019/FeatureServer/0
- https://www.siet-chile.cl/descargables/

## Reglas de integración
No publicar las matrices como disponibilidad comercial, usuarios únicos ni extracción directa del portal RNC. No inferir ausencia de cobertura a partir de nulos. No publicar datos sin revisar licencia y período. Preservar CUT original, separar fuentes, validar geometrías, calcular superficies en CRS adecuado y mantener última versión válida. El dashboard y main permanecen intactos.
