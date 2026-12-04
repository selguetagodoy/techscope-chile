# Atlas territorial de telecomunicaciones — integration checkpoint, 2026-12-04

Status: **research preview / not accepted / no production deployment**.
Base TechScope: 4d7fcbdb5d7797a487849ed0456ece007bff6c91.
CDI: d371c94288ad5e5f40424fefa5abf6685dac9196.
RNC: 67bd402d4616e6e32bbcde871aae2adaacf1ea4a.

## Architecture and evidence
The existing /conectividad/ builder now replaces the three legacy RNC blocks with one integrated atlas in the integration branch only. Existing editorial and scientific dashboard retained. Data are segmented into six fact families, a territory dimension, an indicator dictionary, and source hashes. No cartesian joins. CUT is five characters, and a null is not a zero. Private preview contains 45 defined indicators and 61,518 normalized observations; publication-safe mode excludes new RNC and contains 26 indicators/27,082 observations.
- qa/territorial-atlas-inventory.json: exact SHA-256 and row checks on 20 CSVs, manifest itself, 60 upstream CSVs.
- qa/territorial-atlas-statistics.json: grain, range, universe, union/intersection and denominator tests.
- qa/territorial-atlas-publication-policy.json: default deny by dataset, no public RNC fields authorized.
- src/techscope/territorial_atlas.py: model and export.
- scripts/preview_territorial_atlas.py: generates a separate local output tree; no CI private preview.
- tests/territorial_atlas_browser.cjs and tests/territorial_atlas_lighthouse.cjs: actual Chrome/Playwright, axe and Lighthouse test harnesses.

## Publication and legal gate
Resolution 2012/2024 as amended by 2171/2026: https://www.diariooficial.interior.gob.cl/publicaciones/2026/11/27/44610/01/2909017.pdf
No blanket grant of reuse established. The legacy generator copied a research warehouse and ZIPs wholesale, without a field-level release decision. The integration builder does not call those legacy exporters and removes stale RNC site artifacts from the new output. Existing production and pre-existing public Git history are unchanged. No new RNC raw data or private preview assets belong in a public Git branch. Research outputs must stay outside repository trees and on loopback.
The conservative default-deny decision is not a finding that all RNC aggregates are legally secret; each dataset needs origin, reuse basis, field allowlist, disclosure/commercial review, and an explicit decision before a public release. Cell suppression and complementary suppression thresholds not yet validated.

## What works in the first research preview
Hierarchical region/province/commune filtering, PNDR filtering, single operator/technology/period selection, observed territorial fixed/mobile QoS, table and choropleth, 2–5 commune selection, profile family views, shareable filter/commune links, paired CUT Pearson and Spearman with missing-pair count, scatterplot and table. Research RNC download blocked; existing public source data can be exported. No assertion of publication clearance for those source terms beyond their previous public use.
Contemporary individual coverage/population/housing, union and all-four intersections where supplied, zero-network area conditional on layer intersection, collective complementarity and redundancy, population–area and 4G–5G differences, and estimated covered counts. No implication of commercial availability.
Coverage methods original and quantized remain separately identified. Union constraints checked arithmetically; geometry computations not independently rerun. The model is not a causal design.

## Remaining blockers
- Full historical branch/source audit, original-source licenses and updated SUBTEL circular; review of already-public legacy files and assets.
- Exact k=1,2,3, exclusive coverage, pairwise intersection, marginal contribution and cross-technology spatial intersection need compatible local geometries and independent rerun. Cannot be reconstructed uniquely from the marginal/union tables.
- Coverage area km2 requires a confirmed common area denominator. Regional aggregation for unsupported denominators disabled. Population official denominator for Antartica, complete PNDR universe and censal representation remain to integrate.
- Historical comparability and historical layers, urban/rural within communes, network fixed linework, further variables and data completeness per family, infrastructure density and typology sensitivity not fully implemented.
- Multi-operator selection, persisted comparison sets, dedicated region/province profiles, full ten-tab commune profile, regression, boxplots, clusters, correlation matrices, fully governed downloads and indexable profiles remain pending.
- No publication rights inferred from public endpoints. The public-safe builder uses previously published CDI sources; derivative release and terms require a documented review before migration.
- Playwright and axe scope is the new atlas only plus viewport overflow and JS error capture; does not replace full site acceptance. First mobile Lighthouse LCP 5.3 s (performance 71, accessibility 97, best practices 100, SEO 69; private preview noindex). Performance blocker. Re-run on final revision, desktop/mobile, real field metrics if available.
- Previous smoke test for legacy ZIP exports must be migrated to new disclosure-policy acceptance requirements, not silently weakened. No production approval.

## Migration and rollback
1. Reconcile all source versions and approve field-level release; verify sensitivity and inferential disclosure.
2. Re-run deterministic model and cross-source/geospatial QA; validate complete data manifests and tests.
3. Complete UX and statistical functionality; run link audit, Playwright, axe, Lighthouse and mobile/desktop evidence.
4. Build a clean, public-safe candidate, verify absence of raw/restricted data in every static asset, archive and search manifest; compare with baseline.
5. Obtain explicit acceptance. Only then merge to main via reviewed PR and run Pages.
6. Roll back by reverting the integration commit(s) on main after review; rebuild pinned previous production version. If disclosure incident suspected, prioritize disabling distribution and separately review prior Git history and caches.

No merge, no production deployment, no claim of final acceptance.
