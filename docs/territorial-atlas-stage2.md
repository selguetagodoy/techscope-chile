# Stage 2 — territorial atlas, 2026-12-04

Status: local research preview v3; not accepted for public deployment.
Integration base f91c0b9aa0f26d780b47e3766e353c4e1533b253.
The remote main advanced independently to 6f66b1a8edc073cd2c62b3b391081b1ce2a0adb1; no merge or production modification was performed.

## Geospatial overlay
Local caches contain 345 communal WKB clips for each of the eight operator/technology combinations (2,760 total). The reproducible script territorial_overlap_pilot.py checks the original source and boundary SHA-256 against cache names, partitions geometries in EPSG:6933, and computes exactly 0–4 coverage, exclusive/marginal contributions, pairwise overlaps, and 4G/5G collective set intersections. Census weights use area allocation to existing tabulated units, checked against the prior commune-level reconciliation; zero class includes any census-unit area outside the common municipal boundary.
Pilot: 01403, 13120, 08314, 13101. Eight commune/technology partitions and four cross-technology area partitions validated. Individual and union area/population/housing percentages reconciled against the pinned warehouse to tolerance 0.0002 percentage points. Pilot nonrepresentative; geometry/census allocation is not measured service availability. Only 4 of 345 cartographic communes tested. Exact nationwide overlay remains open.
No raw WKB, census units, private pilot values or protected downloads uploaded. Optional TECHSCOPE_OVERLAP_PILOT environment variable only loads a local file in private research mode. Source provenance and hashes maintained in the local model. 4G uses original Claro plus source-quantized PBF for other operators; 5G original source responses.

## New analytical families
Private model with pilot: 115 indicators, 94,221 observations, ten families. 23,182 historical layer observations are distinguished by service/layer name and catalog nominal period; not a homologated trend. 2,168 fixed linework observations, 1,384 demography observations, 2,729 additional station-rate observations, 2,768 covered-km2 observations and 472 overlap pilot facts. No summation across fixed network layers. 4G/5G area denominator from the same boundary used by original 5G union and validated 4G clips. All new RNC facts review_required.

## UX and statistics
Cascading valid period/operator/technology/network selections. Side-by-side all available operators for selected communes at the same period and technology, when supported. Added profile views for history, fixed infrastructure, demography and overlap pilot. Lab adds mean, sample standard deviation, quartiles, exploratory simple OLS/R-squared and IQR outlier flags, no causal interpretation. Scatter uses PNDR color and bounded population marker sizes. Selector series metadata generated once in the index, avoiding eager loading of every family for lab options.

## Browser evidence
Chrome Playwright and axe, 1440x900 and 390x900: tested existing flows, multicolumn operator comparison, regression, historical layers, blocked private pilot export and deep-link reload. No reported JS exceptions, horizontal viewport overflow or axe violations in the tested atlas panel.
Mobile Lighthouse (local initial route, not field CWV): performance 81, accessibility 97, best practices 100, SEO 69, LCP 3.4 s, FCP 3.3 s, TBT 200 ms, CLS 0. Private preview noindex. Not a complete WCAG or production SEO assessment. LCP target not met.

## Remaining
National exact overlays; cross-technology operator-specific spatial comparisons; within-commune rural/urban; historical comparability; source/field publication authorization, disclosure suppression; complete territorial profiles and multi-select operator filter; minimum-test controls, additional laboratory analyses (clusters, matrices, boxplots), official source-level provenance for all derived facts; full QA and migration. Reconcile independently advanced main before any release. No change to main or deployment.
