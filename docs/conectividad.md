# Observatorio de conectividad en TechScope Chile

Ruta pública: <https://selguetagodoy.github.io/techscope-chile/conectividad/>

## Arquitectura

- **Fuente científica:** [Chile Digital Inclusion](https://github.com/selguetagodoy/Chile-Digital-Inclusion) (datos, scripts, DOI 10.5281/zenodo.22921190). TechScope no escribe en ese repositorio.
- **Publicación:** `.github/workflows/deploy-pages.yml` clona `Chile-Digital-Inclusion@main` en cada despliegue y ejecuta, en orden:
  1. `techscope.connectivity_integration`: valida el contrato de datos, copia el visualizador y sus datos a `site/conectividad/`, genera hallazgos, pre-renderiza las cifras principales, agrega JSON-LD `Dataset` y `BreadcrumbList`, el manifiesto SHA-256 y los accesos desde portada, navegación, Telecomunicaciones, Estadísticas y Atlas, fichas territoriales (346 comunas y 16 regiones), catálogo de datos y buscador interno.
  2. `techscope.connectivity_check`: verifica la ruta generada (hallazgos estáticos, KPIs, JSON-LD, descargas, checksums).
  3. `techscope.search_discovery` y `techscope.link_audit`.
- El resultado se publica solo como artefacto de Pages; no se versiona en `site/`. Por eso ninguna captura automática puede sobrescribir la integración.

## Contrato de datos (falla la publicación si no se cumple)

| Control | Regla |
|---|---|
| Archivos obligatorios | `index.html`, assets del visualizador, maestro integrado y base, snapshot SUBTEL, series 4G/5G y Ookla |
| Maestro comunal | 346 filas, 346 códigos únicos, columnas mínimas presentes |
| Geometría | ≥ 345 polígonos; todos los códigos existen en el maestro (Antártica 12202 sin polígono, documentado) |
| Series | al menos 4 períodos |
| Ruta publicada | ≥ 6 hallazgos estáticos, 4 KPIs pre-renderizados, `Dataset` con ≥ 8 distribuciones, canonical, descargas existentes, SHA-256 coincidente |

Si un control falla, el job termina con error y GitHub Pages conserva el último despliegue válido.

## Motor de hallazgos (`connectivity_insights.py`)

Cada hallazgo contiene titular, cifra, período, fuente con URL, contexto, limitación metodológica y enlace al gráfico o a una vista del explorador con estado en la URL. Se recalculan en cada despliegue. Reglas:

- Solo afirmaciones descriptivas; las asociaciones se expresan como correlaciones con advertencia explícita de no causalidad y de falacia ecológica.
- Variaciones comunales de Ookla solo con ≥ 100 tests en ambos trimestres.
- Salidas: `conectividad/data/insights/connectivity_insights.json` y `.csv`.

## Estado compartible del explorador

Parámetros de URL: `ind` (indicador), `reg` (código de región), `min` (mínimo de tests: 0, 30, 100, 300), `ord` (`concern`, `desc`, `asc`), `lim` (`15`, `50`, `all`), `esc` (`quantile`, `continuous`), `c` (comuna seleccionada), `cmp` (hasta tres códigos separados por coma). La URL solo se modifica después de una interacción o si el visitante llegó con parámetros.

## QA local

```bash
git clone --depth 1 https://github.com/selguetagodoy/Chile-Digital-Inclusion ../chile-digital-inclusion
cp -r site /tmp/build
PYTHONPATH=src python3 -m techscope.connectivity_integration --site /tmp/build --source ../chile-digital-inclusion
PYTHONPATH=src python3 -m techscope.connectivity_check --site /tmp/build
```
