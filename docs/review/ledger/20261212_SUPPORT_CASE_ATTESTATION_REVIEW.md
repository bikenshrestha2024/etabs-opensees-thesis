# 2026-12-12 — support-case source attestation supersession

The [integrated tracked-tree audit](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/48996631567) reported three source attestation issues. The registered inspections for `select_support_case`, `require_runtime_support_case` and `solver_reaction_support_tags` pinned blob `8cf25ee246b9668b93ce4fc4690f9e34e4de17b1`. The current support-case source is blob `caefe895eb005aa579f95d8452f88f520167e27c`. The recorded inspections cover the former blob.

The three original rows are preserved in the [superseded ledger](20261212_SUPPORT_CASE_SUPERSEDED_ATTESTATIONS.csv). The [active ledger](semantic_review_attestations.csv) continues to describe exact-blob inspections. A new review of the current support source and native ETABS restraint-transfer verification remain open. This ledger update makes no change to the solver, the 32 physical foundation supports, or the handling of the 44 wall mesh points.
