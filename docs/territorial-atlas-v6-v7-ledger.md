# V6/V7 execution ledger — 2026-12-06

Branch integration/territorial-atlas-20261204; public production unchanged.

| ID | Priority | Status | Evidence / next step |
|---|---|---|---|
| V6-01 | P0 | Verified | Local worktree recovered; 11 remote commits fast-forwarded without overwriting dirty files. |
| V6-02 | P1 | Partial | Private checkpoint 68/345, 204 rows, 9 new communes, zero errors, 164.73 s, 2 indexed workers. 277 pending; 29 earlier records need extended-field backfill. No concurrent writers. |
| V6-03 | P1 | Pilot reconciled | 3 communes, 24 stratum records; 12 comparisons to collective union; maximum absolute difference < 5e-7 percentage points. No private figures or assignments published. |
| V6-04 | P2 | Executed | 24 residual Moran specifications and 16 leave-one-region-out CV specifications; public CDI pinned source; commit 3696fc179; QA JSON includes provenance. Residual shuffle p is exploratory; fixed-internet share compositionally related to outcome. |
| V6-05 | P1 | Built | V6 public and private local builds passed (22 and 31 resource checks respectively); public Playwright 1440/390 passed including protected multivariate URL returning 404. Private browser test not yet confirmed at ledger creation. |
| V6-06 | P2 | Pending | Regional CV for RNC models after rights review; calibrated residual spatial diagnostics, SAR/SEM and spatial block sensitivity. |
| V6-07 | P1 | Pending | Backfill 29 earlier records via isolated checkpoint and validated replacement; finish national processing. |
| V6-08 | P3 | Pending | Full browser, accessibility, Lighthouse, main reconciliation and release approval. |

Sources: CDI commit d371c94288ad5e5f40424fefa5abf6685dac9196; CSV blob fb42acef624121c727654be2cb865a50c2c6f912; geometry blob 423a083fcebede497053237cf82b9bed9e77599f.

Reproduction: use existing RNC virtual environment in Downloads/RNC-Chile/.venv/Scripts/python.exe (Windows Store python alias failed). Resume with territorial_overlap_pilot.py --all --workers 2 --seconds 120 --spatial-index and original private cache/output paths from continuity ledger; verify current process/checkpoint before any restart. Do not stage scratch patch scripts or private outputs. No main merge or release.

Private browser attempt failed at overlap indicator selection because optional TECHSCOPE_OVERLAP_PILOT was not set in that build. Retest with explicit checkpoint launched; not yet verified. New --overlap-pilot CLI guard rejects private input for public-safe builds (tested).
