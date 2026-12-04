# RNC research warehouse — acquisition-first snapshot

This branch intentionally leaves the public connectivity UI unchanged. Data products are independent of presentation.

## New acquisition
- CRM July 2025: 58,131 source records, 1,526 commune/company groups, 346 CUT after reconciliation by official commune name and region. Original codes use historical administrative boundaries; two explicit aliases verified by both source codes. Raw-code grouping remains an audit input, not the preferred matrix.
- Fixed-network profiles: seven public Of468 layers, 19 categories; record counts reconcile against source counts. Length attributes are kept without an accredited unit, never interpreted as kilometers. Do not sum possibly overlapping layers.
- SIET 2025 edition: all 33 columns of 345 commune records (26 indicator columns and seven identifiers/classification), 56 provincial rows, original dictionary positions. Reference years vary; blanks and source "Sin datos" retained.
- Historical original geometry: WOM 5G December 2022 (313 positive communes), Movistar 5G December 2022 (333) and December 2023 (337); each includes 346 rows. Together with existing WOM 2023 and current 2025 layers, the warehouse has nine complete original layer/period/operator series. Source scope and completeness not homologated.
- Coverage long table combines nine complete original layer/period/operator series; each has 346 commune rows. Missing Antarctic geography remains null. Never infer a temporal change without validating source scope and methods.
- Upstream registry: 155 existing version-pinned data assets. Five fixed-access linework and quality tables are copied as separate evidence, not added to estimated InfraCo lengths.

## Provenance and QA
- Every warehouse asset has a SHA-256 and file size in manifest.json; CSV row counts supplied.
- Sources: public ArcGIS read-only query endpoints and official SIET workbook. No CAPTCHA bypass, restricted layers, addresses, individual coordinates, or census microdata in published files.
- Original RNC citizen portal is a separate service; the date or scope of a cataloged ArcGIS layer cannot be assumed to match the portal.
- Source date "nominal" is extracted from layer name where present.
- Use the reconciled CRM table, not the raw historical-code table, for current CUT joins. Station records are not unique physical sites or active stations.
- Preserve separate variables for original territorial coverage, generalized territorial coverage, population pilot, registered access counts, and estimated network length.
- Historical layers and source catalog entries are not observations of comparable geographic coverage until geometry processing and review are complete.
- Upstream linework inherits its source methodology and QA; no assumption that its lengths equal the independent GPON correction estimate.

## Open work
Original 4G layers for Entel, Movistar, WOM are not recovered; historical Entel 2022/2023 and other catalogued layers remain pending until full source counts and valid outputs are reconciled. National population coverage remains incomplete. No commercial availability per operator/address inferred from access, station, or network counts.

## Reproduction
Scripts in scripts/ plus previous RNC research scripts. Use a separate local working directory with the same declared input file names and public sources; Python requests, openpyxl, shapely, numpy and pyproj. The local scripts assume the RNC-Chile workspace and a clone of TechScope and upstream. This is a research snapshot, not a turnkey production ETL. No change to atlas HTML or frontend.

## Expanded station inventories
The CRM source field caes_perio confirms July 2025. The technology field tite_cod reports 2G/3G/4G/5G. 58,131 records reconcile to 4,249 commune/company/technology groups. STI April–May 2024 is nominal from layer name; all 50,906 records reconcile to 4,632 groups. The combined long table contains 8,881 groups across two non-homologated inventories. The source code profiles preserve original labels without inventing a codebook. The historical registry lists 125 layer references and explicitly identifies four fully processed historical layers.

## Ampliación de agregados e inventario histórico
Los archivos estaciones_region_empresa_tecnologia_2024_2025.csv (477 filas), estaciones_nacional_empresa_tecnologia_2024_2025.csv (32), estaciones_comuna_tecnologia_2024_2025.csv (2729) y estaciones_tasa_registros_comunal.csv (2729) preservan los dos universos de origen. Las tasas son registros por 10.000 habitantes del Censo 2024, no estaciones físicas únicas, cobertura o servicio activo. El archivo historical_totals_preflight.csv verifica metadatos y recuentos de 28 capas históricas totales de 2022–2023; la recuperación de geometrías completas es una validación independiente. Los recuentos de polígonos no son número de sitios ni medidas comparables de cobertura.

## Actualización de geometrías históricas y superposición
La matriz longitudinal contiene 3806 registros de 11 combinaciones originales; 6 capas históricas de 125 ya se procesaron. Se incorpora Movistar 2G diciembre 2022, con 318 comunas de intersección positiva. La ausencia de una capa histórica procesada no equivale a ausencia de servicio.
La unión e intersección territorial de las cuatro capas originales 5G usa EPSG:6933, recortes comunales y validación de áreas individuales. No equivale a cobertura comercial ni poblacional.
El piloto de población estima la cobertura de al menos una de las cuatro capas en 24 comunas no aleatorias, sin extrapolar al universo nacional.
