# TechScope Chile

> Independent technology policy and regulatory intelligence observatory for Chile. Public-source monitoring, digital economy statistics, territorial data, ICT procurement and automated reports.

[![Live platform](https://img.shields.io/badge/Live_platform-Explore-174B5B?style=flat-square)](https://selguetagodoy.github.io/techscope-chile/) [![Stars](https://img.shields.io/github/stars/selguetagodoy/techscope-chile?style=flat-square&logo=github)](https://github.com/selguetagodoy/techscope-chile/stargazers) [![Research portfolio](https://img.shields.io/badge/Research-Portfolio-17354A?style=flat-square)](https://github.com/selguetagodoy)

Observatorio estático de información pública sobre tecnología, regulación y economía digital en Chile. Proyecto independiente desarrollado por Sebastián Elgueta Godoy y publicado mediante GitHub Pages.

**Sitio público:** https://selguetagodoy.github.io/techscope-chile/ · [Portafolio profesional](https://selguetagodoy.github.io/) · [HealthScope Chile](https://selguetagodoy.github.io/healthscope/)

[![Captura y reportes](https://github.com/selguetagodoy/techscope-chile/actions/workflows/automation.yml/badge.svg)](https://github.com/selguetagodoy/techscope-chile/actions/workflows/automation.yml) [![Publicación](https://github.com/selguetagodoy/techscope-chile/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/selguetagodoy/techscope-chile/actions/workflows/deploy-pages.yml)

## Qué incluye

- Portada editorial con destaques semanales, buscador, taxonomía y filtros reutilizables por industria.
- Radar regulatorio, proyectos legislativos, comunicados y prensa con enlace a la publicación original.
- Estadísticas de SUBTEL y Banco Mundial; capa territorial de hogares del Censo 2024.
- Atlas territorial con cartografía comunal DPA 2020 de IDE Chile / SUBDERE, mediante el servicio GeoIDE MINVU. La licencia se declara como no especificada en los metadatos públicos consultados.
- Licitaciones TIC de Mercado Público y agenda de comisiones de la Cámara como conectores independientes.
- Reportes diarios, semanales y mensuales en Markdown, HTML, texto y CSV; feed RSS en `site/feed.xml`.
- Catastro de fuentes con clasificación A (incorporación inmediata), B (extracción adicional) y C (incorporación futura) en `config/research_sources.json`.
- Conservación del último snapshot válido: una extracción fallida marca cobertura parcial y no elimina datos previos.

La portada tiene un conjunto inicial de estadísticas identificadas como instantánea. Las demás series se alimentan después de la primera captura programada. Los registros y series siempre muestran su fecha y fuente; no se interpretan los datos en forma estratégica.

## Arquitectura

GitHub Actions ejecuta conectores Python con `requests`, `lxml` y `openpyxl`. La salida se normaliza en JSON; `site/` consume esos archivos sin servidor ni base de datos externa. Los informes y capturas quedan versionados junto al código. No se almacenan copias completas de normas ni noticias.

```text
Fuentes oficiales y públicas
  → conectores independientes
  → normalización, deduplicación y estado por fuente
  → data/*.json y data/datasets/*.json
  → generación de informes y archivos estáticos
  → GitHub Pages (publicación automática tras capturas exitosas y manual)
```

## Captura local

Requiere Python 3.11 o superior.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m techscope collect --force
PYTHONPATH=src python -m techscope build
PYTHONPATH=src python -m techscope report --kind daily
python -m http.server 8000 --directory site
```

En Windows, activa `.venv\\Scripts\\activate` y configura `PYTHONPATH=src` en CMD o PowerShell.

## Fuentes activas y accesos

La configuración de `config/sources.json` incluye Cámara, Senado, Diario Oficial, BCN LeyChile, ANCI, feeds RSS de SUBTEL y FNE, Pisapapeles, agenda de comisiones de la Cámara, series SUBTEL, Censo 2024, Banco Mundial y límites comunales DPA 2020 de IDE Chile / SUBDERE servidos por GeoIDE MINVU.

ChileCompra requiere un ticket gratuito de API, obtenido según el procedimiento oficial de Mercado Público. El ticket se guarda en **Settings → Secrets and variables → Actions** con el nombre `CHILECOMPRA_API_TICKET`. Mientras no exista, TechScope conserva los datos previos y muestra “requiere clave”; no expone el valor en el sitio ni en los logs.

`config/research_sources.json` mantiene el catastro investigado, formatos, frecuencia, cobertura histórica, granularidad, método, requisitos de acceso, restricciones y prioridad. Que una fuente figure en el catastro no significa que ya tenga un conector activo.

## Actualizaciones programadas

El workflow `automation.yml` captura cada tres horas, comprueba enlaces por lotes rotativos cada día y genera cortes de reporte a las 08:05, 12:05 y 16:35. También ejecuta reportes semanales y mensuales. Las tareas usan `America/Santiago`; GitHub puede iniciar una ejecución programada con retraso, por lo que los cortes tienen minutos de margen. Los reportes avanzan desde el cursor anterior y distinguen cobertura parcial de ausencia confirmada de novedades.

La validación diaria recorre hasta 200 enlaces por ejecución y conserva un cursor, de modo que el control cubre progresivamente todo el registro sin revisar solo las publicaciones más recientes.

## Configuración y publicación en GitHub

1. Crear un repositorio y subir el contenido de esta carpeta a la rama principal.
2. En **Settings → Actions → General**, permitir que los workflows escriban archivos en el repositorio.
3. En **Settings → Pages**, seleccionar GitHub Actions como origen.
4. Agregar el secreto `CHILECOMPRA_API_TICKET` cuando se quiera activar ese conector.
5. Revisar las capturas en la pestaña Actions. Una ejecución exitosa activa el flujo de publicación.
6. `TechScope · publicación en GitHub Pages` también se ejecuta cuando cambian archivos de `site/` en `main` y permite publicación manual.

## Reportes y filtros

`PYTHONPATH=src python -m techscope report --kind daily|weekly|monthly` crea Markdown, HTML, texto plano y CSV con fuentes enlazadas. La interfaz permite copiar el texto, descargar una serie estadística y exportar como CSV el conjunto de registros filtrado. La URL conserva `q`, `category` e `industry`, por lo que los filtros sectoriales se pueden reutilizar y compartir.

Los informes se publican en HTML, texto, CSV y PDF mediante ReportLab, sin navegador headless. La cobertura parcial se declara cuando hay fuentes sin captura correcta.

## Datos territoriales y límites

- El Censo 2024 muestra hogares que declaran disponer de ciertos servicios. Sus porcentajes no representan cobertura, calidad o velocidad de red.
- La geometría DPA es de referencia 2018. Su atribución y circulación deberán verificarse con DIFROL antes de distribuir derivados cartográficos.
- Se dibujan límites administrativos y valores censales agregados. No se publican ubicaciones de infraestructura crítica ni se estiman datos territoriales.
- Las teselas del mapa usan OpenStreetMap y conservan su atribución; el uso público debe respetar su política de teselas.
- Las noticias se resumen en forma breve y se enlazan al contenido original; el sitio no redistribuye artículos completos.
- Los datos estadísticos antiguos conservan explícitamente período, unidad y enlace de fuente.

## Modelo de datos

Los registros incorporan `id`, `source_id`, `external_id`, `record_type`, `title`, `summary`, `published_at`, fechas de captura/cambio/última detección, organismo, categorías, etiquetas, URL, estado y hash de contenido. Los indicadores usan `id`, `title`, `unit`, `frequency`, `territorial_level`, `source_url`, `period_start`, `period_end` y observaciones `{period, value}`. Las tablas territoriales guardan códigos CUT y valores publicados por la fuente.

## Estructura del repositorio

```text
.github/workflows/      automatización y publicación
config/                 fuentes activas, catastro y taxonomía
data/                   registros, cursores y snapshots de conectores
site/                   sitio estático y JSON públicos
src/techscope/          CLI, conectores, pipeline y reportes
```

Las dependencias están limitadas a Python y librerías web abiertas cargadas por CDN (Chart.js y Leaflet). No se utiliza una base de datos externa, chatbot, API de IA de pago, servidor permanente ni cuenta de usuario.

## Community and collaboration / Comunidad y colaboración

This is an independent public-source research project. Researchers, policy analysts and developers are welcome to suggest sources, report incorrect data, improve documentation and propose reproducible connectors.

- [Report an issue or propose a source](https://github.com/selguetagodoy/techscope-chile/issues/new).
- Include the source URL, date, affected record or module, and steps to reproduce when relevant. Do not include personal, patient or confidential client information.
- For code contributions, open a focused pull request explaining the change and its validation. Preserve source provenance, data limitations and the existing editorial distinction between verified and pending records.
- If this project is useful, consider starring the repository and [following the research portfolio](https://github.com/selguetagodoy).

**Español:** Se reciben propuestas de nuevas fuentes públicas, correcciones de datos y mejoras de documentación o código mediante Issues y Pull Requests. No se deben compartir datos personales ni información confidencial.

## Recuperación selectiva de fuentes

En GitHub Actions, ejecutar «TechScope · captura y reportes» manualmente con el campo `source` (ID exacto de fuente activa). En un entorno local autorizado, con las dependencias instaladas, usar `python -m techscope collect --force --source anci-news --source sernac-noticias` con `PYTHONPATH=src`. La ejecución local se identifica como `local_manual`; no certifica disponibilidad desde GitHub Actions. No se deben sortear restricciones de acceso ni publicar credenciales. La Cámara conserva su enlace institucional y un estado de cobertura parcial cuando las citaciones no están disponibles.

## Verificación de integridad y actualización manual

La captura y el despliegue verifican los destinos locales de todas las páginas HTML antes de publicar. Ejecutar localmente con PYTHONPATH=src python -m techscope.link_audit --site site. La comprobación excluye enlaces externos y fragmentos dinámicos: no sustituye el monitoreo de fuentes. El botón público Actualizar comprueba si existe un nuevo corte; la captura forzada está reservada a administradores mediante [GitHub Actions](https://github.com/selguetagodoy/techscope-chile/actions/workflows/automation.yml). No se requiere exponer un token de GitHub en el navegador.


## Actualización complementaria Q3 2026 · 3 de diciembre de 2026

Ookla julio–septiembre de 2026: descarga fija 422,733 Mbps (637.455 tests), móvil 90,920 Mbps (137.207 tests); variación Q2–Q3 +0,396% y −4,625%. Promedios de tiles ponderados por tests, no medianas del índice global ni cobertura de hogares.

- [Nueve bases Q3: agregados, rankings, comparaciones y serie longitudinal](https://github.com/selguetagodoy/Ookla/tree/main/data/q3-2026)
- [Tiles canónicos y datos territoriales](https://github.com/selguetagodoy/Chile-Digital-Inclusion/tree/main/data/ookla)
- [Series SUBTEL septiembre 2026](https://github.com/selguetagodoy/Chile-Digital-Inclusion/tree/main/data/subtel_sector_series)

Fuente: [Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps](https://github.com/teamookla/ookla-open-data), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/); análisis de Sebastián Elgueta Godoy. Datos complementarios; no modifican el universo ni el snapshot citable del estudio original.
