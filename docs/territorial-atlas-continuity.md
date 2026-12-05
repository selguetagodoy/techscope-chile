# Stage 4 — autonomous execution / continuity ledger

## Verified checkpoint
Research preview V5, branch integration/territorial-atlas-20261204. Base f74b40bd3c776f3930f479610d6f8b7dd6001df3; origin/main 6f66b1a8edc073cd2c62b3b391081b1ce2a0adb1 before this execution. No main merge or Pages deployment.

- 127 indicators; 99,301 private normalized facts; 5,552 overlap facts.
- 44/345 communes fully checkpointed for the earlier common 4G/5G overlap schema; 15 additional communes in this execution, with new operator-specific cross-technology area and collective census-weighted cross-technology estimates. Earlier 29 need backfill of those new fields. No claim of national completeness.
- Two workers, 150.7 seconds wall time, zero recorded errors; 8 logical CPUs and ~1.5 GB free RAM observed before start. Retain conservative worker limit. Thread pool uses single writer and atomic whole-commune checkpoints.
- Experimental spatial-index path: two communes and 344 scalar comparisons, max absolute discrepancy 7.11e-15. Baseline concurrent 27.30/49.09 s versus indexed single-worker 20.90/38.25 s; workload contention differs; no controlled speedup claim. Further benchmark and memory profiling required. Default path remains original.
- Census cache fields inspected: OBJECTID, CUT, MANZENT, n_per, n_vp. No verified urban/rural flag in inspected file. Do not infer it from identifier; retrieve official compatible classification or boundaries.
- Public-safe build: 26 indicators; only adoption, inclusion, performance and index JSON. No RNC, overlap, typology or diagnostics files in tested route. Public browser tests confirm 404 for four protected URLs at desktop and mobile.
- Private V5 browser tests pass at 1440x900 and 390x900, including diagnostics, five-number plots and blocked export; zero reported JS errors, horizontal overflow or axe violations in evaluated panel. Public V5 browser tests pass at both sizes. Legacy Python full-route smoke updated for new architecture, not executed locally because Python Playwright unavailable; preserve remaining old-route checks. Full acceptance pending.
- Lighthouse mobile private loopback: 86 performance, 97 accessibility, 100 best practices, SEO 69 (noindex); LCP 3.4 s, FCP 2.4 s, TBT 180 ms, CLS 0. Prior 87 performance; no improvement claim. Target LCP 2.5 s unmet. Not field Core Web Vitals.

## Scientific diagnostics
K-means solutions k=3–6 evaluated using silhouette, Davies-Bouldin, Calinski-Harabasz. k=3 best on all three among tested alternatives (0.2714, 1.2309, 149.4060). k=4 silhouette 0.2533; Ward k=4 vs K-means ARI 0.3764. Weak separability; retain 4-group exploratory baseline for continuity and show competing solution diagnostics, not an official or optimal classification. Sample sensitivity: minimum 30/50/100/200 tests gives 316/300/264/170 complete cases, ARI 0.853/0.894/1/0.722 on common cases relative to 100. No causal or representative sampling claim. All new diagnostic data private.

## Governance
RE 2171/2026, published 27 Nov 2026, modifies RE 2012/2024. Official text: https://www.diariooficial.interior.gob.cl/publicaciones/2026/11/27/44610/01/2909017.pdf ; consolidated BCN: https://www.bcn.cl/leychile/navegar?idNorma=1208512&idVersion=2026-11-27 .
Article 6 limits what SUBTEL publishes through citizen portal, provides for non-identifying aggregate indicators, and preserves transparency law and secrecy/reservation grounds. Articles 7–8 concern security and operator identification of potentially sensitive fields, not a blanket independent republication ban or automatic confidentiality. Transitory provision requires operating circular within 30 days after publication; search on 4 Dec did not locate it. Do not infer approval for third-party redistribution. Keep field-level deny-by-default and private outputs outside repository; no raw data or local assignments committed.

## Reproduction and next priorities
Worktree: C:\Users\sebas\techscope-territorial-atlas-20261204
Source cache: C:\Users\sebas\Downloads\RNC-Chile
Private checkpoint: C:\Users\sebas\techscope-atlas-overlap-private\overlap-pilot.json
Preview: C:\Users\sebas\techscope-territorial-atlas-preview-v5
Public-safe preview: C:\Users\sebas\techscope-territorial-atlas-public-safe-v5
Evidence: C:\Users\sebas\techscope-territorial-atlas-evidence-v5

Resume from existing validated checkpoint, outside repository:
```powershell
& "$env:USERPROFILE\Downloads\RNC-Chile\.venv\Scripts\python.exe" "$env:USERPROFILE\techscope-territorial-atlas-20261204\scripts\territorial_overlap_pilot.py" --cache "$env:USERPROFILE\Downloads\RNC-Chile" --out "$env:USERPROFILE\techscope-atlas-overlap-private" --all --workers 2 --seconds 180
```
1. Remaining 301 communes; backfill 29 older cross-technology records; verify source hashes and denominators; controlled performance benchmark.
2. Verify official INE urban/rural geography and classification before intracommunal estimates.
3. Complete PCA, multiple regression, residual diagnostics, spatial autocorrelation with justified weights; compare standardized and robust scaling and threshold bias; map and profile alternative clusters.
4. Finish native public-safe full-route smoke, accessibility and screenshot audit; optimize initial route; validate deployment CI and reconcile independent main changes.
5. Rights review, suppression and metadata provenance; public release only after explicit approval.
