# Stage 3 — territorial atlas (2026-12-04)

Research preview v4. No production deployment or merge.

## Spatial checkpoint
29 of 345 cartographic communes processed (8.4%); 87 communal/technology partition records; 3,422 normalized overlap facts. The bounded --all --seconds option resumes only completed whole-commune checkpoints and verifies source/boundary hashes. Two bounded runs finished normally; the remaining 316 communes are not represented by the pilot and must be computed before national claims. Individual and union areas, population and housing estimates reconciled against the pinned matrices by the model. Private output stays outside Git.

## Multivariate typologies
Eight variables from RNC, CDI and Ookla across 2024, June 2025, Q3 2026 and September 2026. Complete-case analysis includes 264/346 communes; 82 excluded, principally the exploratory minimum of 100 Q3 mobile tests. Standardized Euclidean k-means++, ten starts, fixed seed, k=3–6 explored. Four clusters selected as an exploratory display, not an empirically optimal or official classification. Adjusted Rand agreement across two seeds: 0.9501; not a measure of out-of-sample validity. Six nonexclusive percentile-rule hypotheses assessed at Q20/Q80, Q25/Q75 and Q30/Q70; 183/264 cases had identical flags. The low-coverage-diversity flag uses low collective complementarity as a proxy, not competition or operator counts. Selection bias, mixed observation periods and noncausal interpretation explicitly apply. Assignments and centers are local-only.

## Other changes
Regional, provincial and PNDR group views preserve the selected indicator and dimensions, show valid counts and simple means, and calculate weighted ratios only when denominators exist. Common area denominators used for territorial coverage ratios; station rates are calculated per 10,000 residents. No fabricated aggregate where incompatible. Compressed communal GeoJSON with raw fallback. Model: 115 indicators, 97,171 normalized observations (research); public-safe model: 26 indicators, excludes overlap and typology. Existing rights review remains outstanding.

Playwright Chrome tests at 1440 and 390 px: passed including provincial view and typology. No reported JS errors, viewport overflow or axe violations in assessed panel. This is not a full accessibility certification. No private research data files staged.

Remaining: national geospatial coverage, census urban/rural intersections, fuller territorial profiles, scientific sensitivity and external validation, disclosure review, performance acceptance, reconcile upstream main. Do not merge without approval.
