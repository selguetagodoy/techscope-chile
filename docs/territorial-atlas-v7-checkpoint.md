# V7 checkpoint — 2026-12-06
- Previous V6 private browser results verified: 1440/390, no JS errors, overflow or axe violations in assessed panel.
- Backfill: all 29 legacy communes reconciled and replaced, 4 new communes, 72/345 total, 216 rows, 273 pending, zero recorded errors, 172.72 s, 2 workers. Backup retained outside Git. New --backfill flag checks legacy numeric fields before replacement, preserves failed old entries. No new private data committed.
- Public CDI pinned d371c94288ad5e5f40424fefa5abf6685dac9196: 27 OLS/SAR/SEM fits (3 thresholds, 3 k values, 3 models), all direct determinant likelihood checks agree within 1.14e-13; SEM lowest AIC in 9/9 specifications. Same data/weights; not independent external package replication. No causal inference.
- Private spatial diagnostics UI with threshold/k selectors and aggregate residual Moran, regional CV, SAR/SEM comparison. Public output denies the spatial research artifact. V7 public Playwright passes 1440 (gzip) and 390 (forced raw fallback); private V7 build/browser retest launched, not yet verified at this checkpoint.
- Public family JSON transfer bytes: adoption 755902 -> 26836; inclusion 2198762 -> 62111; performance 7138896 -> 310496. Raw files retained as fallback, so repository/build storage increases. No measured Lighthouse improvement claimed.
- Remaining: 273 communes, urban/rural scaling beyond three pilot communes, external spatial model cross-validation, private V7 browser and Lighthouse, public rights review and main reconciliation. No production merge.

V7 private build passed with 43 resource checks; Playwright and axe-core assessed panel passed at 1440/390, including spatial threshold control, three diagnostic tables and prior V6 functionality. Only non-data QA summary committed.

Public V7 loopback mobile Lighthouse: performance 73, accessibility 97, best practices 100, SEO 100; LCP 5.0 s, FCP 3.4 s, TBT 150 ms, CLS 0. Performance acceptance not met; initial route profiling remains necessary. Transfer gains apply to on-demand atlas data, not necessarily initial route.
