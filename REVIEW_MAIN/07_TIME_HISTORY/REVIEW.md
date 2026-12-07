# Cross-cutting time-history review

## Shared review ZIP verification · 2026-12-07

The Linear and Nonlinear history GUIs share the review ZIP publisher. It previously checked the manifest and each listed file but could publish unlisted members. The exporter now compares the complete member list with the manifest before reading member bytes. Missing, extra and duplicate entries stop publication. It also uses a short staging filename so a valid final archive path has enough room for staging. The case-local `07_EXPORT_ZIP` layout and dated names follow the existing routing contract. [Exporter guide](../../docs/source/components/ui/history_review_tools.py.md) · [ZIP routing](../../docs/architecture/20261122_CANONICAL_REVIEW_ZIP_ROUTING.md)

Synthetic tests exercised both analysis types, including unlisted members, staging length, preserved prior ZIPs, source mutation and canonical run routing. Private Windows GUI export and workbook opening remain unverified. Full-record performance, native gravity state transfer and structural acceptance are covered by the separate research gates below. [Review scope and test evidence](../../engineering/agent_edits/2026-12-07/07-history-zip-integrity.json)

## Saved workbook routing · 2026-12-07

The **Open saved Excel** button previously opened the first matching workbook beside the selected JSON summary. It could bypass the canonical workbook in `03_EXCEL` or open another revision from the same directory. The viewer now takes the analysis name and revision from the selected summary, checks the same run's `03_EXCEL` first, and falls back to the exact workbook beside the summary. If both are missing, the viewer identifies the selected summary in the message. [Viewer guide](../../docs/source/components/ui/history_results.py.md)

The review traced both history runners, the shared presentation copy, the compatibility launcher, and the saved-results window. Tests reopened generated Excel fixtures for both canonical run layouts and checked flat exports, missing workbooks, and competing names. File pairing establishes a path and revision match. Content provenance, private Windows Excel launch, full-record performance, native gravity state transfer, and engineering acceptance remain open. [Review scope and verification](../../engineering/agent_edits/2026-12-07/07-cross-cutting-history-workbooks.json)

## Existing research records

- The early Kobe review records a partial YX log. The later audit records the completed XY/YX pair. [Partial log review](20261112_KOBE_LINEAR_PARTIAL_BATCH_AND_PERFORMANCE_REVIEW.md) · [Full-pair audit](../05_LINEAR_TH/20261112_KOBE_FULL_PAIR_TIMING_DRIFT_AND_PERIOD_AUDIT.md)
- The speed review proposes controlled trials and defines the 25-storey substructure gate. [Performance and substructure review](20261112_LINEAR_SPEED_AND_25_STOREY_SUBSTRUCTURE_GATE.md)
- The preload decision records the adopted gravity equilibrium and signed P-Delta initialization method. [Preload decision](20261113_NBC_GRAVITY_PRELOAD_TO_EQ_TRANSIENT_DECISION.md)
