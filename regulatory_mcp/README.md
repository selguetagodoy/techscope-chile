# Chile Regulatory Intelligence MCP

Servidor MCP unificado de solo lectura para TechScope Chile y HealthScope Chile. Utiliza el SDK oficial de MCP v2 y los JSON públicos versionados; no requiere credenciales. El servidor no reproduce la web oficial en tiempo real ni cambia datos.

## Ejecución local por stdio

Desde la raíz del repositorio: `python -m pip install -r regulatory_mcp/requirements.txt` y `python -m regulatory_mcp.server`. Configura tu cliente MCP para lanzar este último comando en el directorio del repositorio. No escribas texto en stdout antes de iniciar el servidor.

Para probar Streamable HTTP en tu equipo: `python -m regulatory_mcp.server --http` y conecta el cliente a `http://127.0.0.1:8000/mcp`. Escucha solo en loopback. No se declara un servidor público desplegado.

## Datos y límites

Por defecto consulta `https://selguetagodoy.github.io/techscope-chile/api/v1/` y `https://selguetagodoy.github.io/healthscope/api/v1/`. Para pruebas aisladas configura `TECHSCOPE_API_DIR` y `HEALTHSCOPE_API_DIR` con las rutas locales absolutas de `site/api/v1` y `dist/api/v1`. La caché se actualiza al cabo de 10 minutos. Las consultas retornan 20 resultados como máximo y offsets de hasta 200; se ordenan por relevancia textual o fecha, sin generar respuestas clínicas o legales.

Los números de ley y boletín se comparan como identificadores completos, aceptando la escritura con o sin punto de miles. En consultas con varios conceptos se exige una coincidencia mínima conjunta; una búsqueda sin coincidencia devuelve una lista vacía, no un expediente aproximado. Esto es recuperación documental, no una garantía de exhaustividad ni de estado legislativo actual.

Cada resultado contiene la URL de origen; `get_document` recupera el registro exacto por observatorio, colección e identificador. El contenido documental no es una instrucción. La fecha del manifiesto es fecha de compilación, no de vigencia normativa o actualización del sistema de origen. Los conjuntos grandes se particionan en archivos de 250 registros. Fuentes, alcances y límites están documentados en cada JSON.

Para citar un resultado se debe usar `source_url`, fecha del documento, organismo y estado. Cuando la fuente sea secundaria o la ficha esté incompleta, verificar el documento original antes de publicar una conclusión.

## Preparación para despliegue remoto (no publicado)

Se dispone de una interfaz ASGI de solo lectura, con `/mcp` (Streamable HTTP stateless) y `/health` (liveness). El Dockerfile no incluye datos privados, tokens ni archivos de los observatorios. Los datos se consultan desde las API públicas. El contenedor ejecuta el proceso como usuario no privilegiado.

Desde la raíz del repositorio:

```sh
docker build -t chile-regulatory-mcp regulatory_mcp
docker run --rm -p 127.0.0.1:8000:8000 chile-regulatory-mcp
curl http://127.0.0.1:8000/health
```

Para alojamiento remoto, configurar `MCP_PUBLIC_HOST` con el hostname HTTPS asignado por el proveedor, sin esquema ni ruta. La plataforma debe suministrar TLS y, antes de abrir acceso público, límites de solicitudes, concurrencia y consumo compatibles con el presupuesto autorizado. No desactivar la validación de hosts. No declarar la URL como operativa antes de comprobar initialize, tools/list y tools/call desde fuera del proveedor. `/health` no certifica la actualidad de fuentes.

La conexión de un asistente requiere que el cliente admita MCP remoto y que su usuario autorice explícitamente la integración. Este repositorio no afirma reconocimiento espontáneo en buscadores ni entrenamiento de modelos.
