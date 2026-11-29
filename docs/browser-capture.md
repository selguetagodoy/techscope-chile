# Capturas de navegador para TechScope

TechScope importa texto visible de las páginas oficiales cuando una fuente bloquea la lectura directa desde GitHub Actions. Los enlaces principales de ANCI y Cámara apuntan a esas páginas; el conector conserva sus endpoints de API como alternativa.

## Flujo

1. Abrir la página oficial en un navegador.
2. Extraer solo títulos, fechas, resúmenes y datos visibles de cada registro; no cookies, sesión, datos ocultos ni respuestas de red.
3. Guardar el resultado como JSON en `data/browser-captures/<source_id>.json`.
4. Subir el JSON a la rama `main`. El cambio activa la automatización, que valida la fuente, convierte los elementos al formato interno y reconstruye el sitio.
5. Si el JSON no existe o venció, el conector intenta la vía automática oficial existente y conserva el último snapshot válido si esa vía falla.

## Formato

```json
{
  "schema_version": 1,
  "source_id": "anci-news",
  "source_url": "https://anci.gob.cl/noticias/",
  "captured_at": "2026-11-29T22:16:13Z",
  "timezone": "America/Santiago",
  "extraction": "visible_text",
  "records": [
    {
      "external_id": "https://anci.gob.cl/noticias/ejemplo/",
      "title": "Título visible",
      "url": "https://anci.gob.cl/noticias/ejemplo/",
      "published_at": "2026-11-29T16:00:00-03:00",
      "published_at_text": "29 de noviembre de 2026 a las 16:00",
      "summary": "Resumen visible en la página oficial.",
      "record_type": "noticia"
    }
  ]
}
```

Para eventos, se agregan `event_date`, `start_time`, `end_time`, `commission`, `venue`, `citation` e `invited`. Todas las URL se validan contra los dominios HTTPS permitidos para cada fuente. La vigencia del JSON depende del valor `browser_capture_max_age_hours` de esa fuente.

Las capturas actuales se guardan en `data/browser-captures/anci-news.json` y `data/browser-captures/camara-agenda.json`.

## Trazabilidad temporal

La importación de una captura existente no renueva la fecha de consulta institucional. El estado público conserva la hora original de captura, el método browser_snapshot y el entorno que procesó el JSON. Para sesiones, event_date identifica la fecha de la reunión; published_at solo se registra si la fuente acredita la fecha de publicación. Una captura no sustituye el seguimiento continuo de la fuente.

## Renovación programada

El workflow automation.yml instala Chromium y ejecuta el extractor ANCI en los cortes de captura (cada tres horas y refuerzo diario), y en ejecuciones manuales aplicables. No requiere una sesión personal de Chrome, cookies ni credenciales. Si la página no responde correctamente o cambia su estructura, el extractor falla sin reemplazar el último JSON válido; el conector conserva la fecha real de captura y usa sus alternativas oficiales.

Cámara: el HTML devolvió HTTP 403 en una prueba de Playwright. No se intenta eludir ese bloqueo. Se mantiene el JSON validado y el conector OpenData institucional; se informa la antigüedad de la captura original. Para una renovación manual autorizada, consultar la página oficial y seguir el formato de este documento.

Prueba local (con Chrome instalado): python -m techscope.browser_capture --channel chrome, con PYTHONPATH=src y playwright instalado.

El runner está fijado en Ubuntu 24.04 para garantizar compatibilidad con Chromium y Playwright 1.51. El resumen de cada ejecución distingue el resultado real de la extracción (incluidos errores tolerados) y fuerza la importación de una nueva captura válida.
