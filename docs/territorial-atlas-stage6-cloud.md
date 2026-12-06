# Cloud execution — 2026-12-06

Laptop was offline (last seen 34 hours earlier). This stage uses the GitHub connector and the pinned public CDI sources only, not local RNC geometries or uncommitted V6 files. No production merge or Pages deployment. Last verified local overlay checkpoint remains 59/345; no claim of additional overlap computation or urban/rural pilot completion.

## Reproducible results

- CDI master CSV pinned at d371c94288ad5e5f40424fefa5abf6685dac9196, blob fb42acef624121c727654be2cb865a50c2c6f912; commune geometry blob 423a083fcebede497053237cf82b9bed9e77599f from same ref.
- 346 statistical communes, 345 compatible geometries, 16 regions; 3,455 arithmetic comparisons across ten denominator candidates, five unavailable, zero discrepancies beyond 0.000051 pp. Internet exclusion and mobile dependence use valid internet households; fixed/mobile internet, computers, urban/rural households and residential connections per 100 households match total households. Arithmetic is not independent proof of semantic definitions or reuse terms; validate source dictionary before changing atlas aggregation.
- National household-weighted no-internet percentage 6.7775 (6,578,219 valid households, 345 communes), versus 11.7540 unweighted mean of available communal percentages. Distinct estimands; do not interchange.
- At Q3 2026 minimum 100 mobile tests: 264 included communes and 82 excluded; rural household shares 12.1326% vs 50.1922%; no-internet percentages 6.4737% vs 15.4448% (weighted). At 50 tests 300 included, 46 excluded; rural shares 12.9302% vs 51.4425%. Threshold selection is associated with rurality and exclusion; not proof of individual sampling bias or causal effects.
- Spatial Moran diagnostics: spherical equal-area approximate centroid of largest polygon, Haversine distance, symmetric union k-nearest neighbors, row-standardized weights, 999 seeded randomization permutations. k=4/6/8 tested for five variables; local conditional permutations and BH-adjusted q for k=6 only. No-internet I 0.5493/0.5370/0.4844, nominal permutation p=0.001. k=6 exploratory local results 23 HH, 31 LL, 2 LH at q<=0.05; no commune-level outputs committed. These are statistical exploratory clusters, not causal or official.
- Long-distance link sensitivity: cap at 100/200/500 km after symmetrized k=6, isolate exclusions accounted for. No-internet I 0.5364/0.5414/0.5399, N=337/343/343. Other variables remain positive; all global permutation p=0.001 in tested specifications. Distances are proximity, not administrative contiguity; very long island links in uncapped model, centroid approximations, sample-specific graph, spatial dependence and multiple comparisons limit inference. Consider true polygon contiguity and residual Moran in subsequent work.

## Files and reproduction

From repository root with the pinned CDI checkout available:
```sh
node scripts/audit_cdi_denominators.cjs ../Chile-Digital-Inclusion/data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv
node scripts/territorial_spatial_statistics.cjs ../Chile-Digital-Inclusion/data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv ../Chile-Digital-Inclusion/geo/chile_communes.geojson
node scripts/territorial_spatial_sensitivity.cjs ../Chile-Digital-Inclusion/data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv ../Chile-Digital-Inclusion/geo/chile_communes.geojson
```
Exact algorithm functions were executed in JavaScript against retrieved real data. Synthetic CSV quoting, Moran I=0.4 and mean-local identity, square centroid, isolate removal, cap bounds and 346-commune reconciliation tested. Node CLI wrappers and complete site/browser integration not executed in this environment. QA JSON includes aggregate results and source blob identities. Local output is opt-in for research; never publish new RNC-derived spatial results absent approval.

## Recovery

No overlapping edits made to the pending V6 local source/UI files. Fetch integration branch on reconnection, reconcile new independent files with local changes before pushing; do not force push. Verify pending local processes, 59-commune checkpoint and hashes. Complete national processing, backfill and urban/rural pilot; validate V6 build, then integrate the new spatial diagnostics and denominator changes with provenance and public/private boundaries. Continue performance acceptance and reconcile main. No background work is promised.
