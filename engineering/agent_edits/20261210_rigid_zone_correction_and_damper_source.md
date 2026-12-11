# Edit record 2026-12-10: rigid-zone correction, literature-only damper note

Editor: Claude Code (Claude Sonnet 5.5, session label; observed model UNKNOWN).

Edited: `docs/review/20261210_GRAVITY_768KN_NODAL_RESIDUAL_DIAGNOSIS.md` (section 7 added), `engineering/proposals/fvd_outrigger_malik2023/RUN_PLAN_FVD_STOREY3_AND_CAP.md` (literature-only damper note).

Why: the repository already has the opt-in `rigid_end_zones` switch, the `ETABS_ELASTIC_GRAVITY_COMPARISON` preset and `tools/etabs_comparison_ablation.py` (2026-11-21). Their recorded results show rigid zones alone worsen the maximum nodal residual (X3), so a prior statement that they were the likely cause is withdrawn.

Not changed: code, defaults, source EDB. No solver run here (no openseespy, no ETABS). Solver evidence is not engineering acceptance.
