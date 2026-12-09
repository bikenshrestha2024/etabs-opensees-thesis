# Edit evidence: NLTHA minimum-data survey (2026-12-09)

- Model: UNKNOWN (not observed in this session).
- Preflight acknowledged before editing: 32 supports plus 44 shear-wall mesh points; full gravity 1.0D+1.0L is separate from the NBC 105:2025 Table 5-1 seismic weight; source EDB untouched.
- Environment: SOFTWARE_ONLY (Linux). No ETABS or OpenSees run. Status: SOURCE_CHECKED only.

## Changes
- `components/sections/verified_source_values.py`: Task 15 block (damping, anchor modes, record count, Newmark pair, slab inertia fractions, Psi range, gauge length) and two DOCUMENTED_DISCREPANCY entries (damping stiffness basis, gravity factor). No existing key or default changed.
- `components/sections/modelling_validation_literature.py`: `damping_survey`, `damping_basis_conflict`, `zapata2025_slab_inertia_fractions`.
- `tests/test_nltha_priority_data_20261209.py` (new, written first; 11 tests; ties the literature to `DEFAULT_INHERENT_DAMPING_RATIO`).
- `LITERATURE/MASTER_LITERATURE_INDEX.csv`: second-pass depth notes on L139, L150, L152, L153, L154, L155; L153 and L155 now PARTLY READ.
- `docs/review/20261209_NLTHA_MINIMUM_DATA_PRIORITY.md`.

## Limits
No paper read in full. The repo default damping was only compared with the papers; nothing was run natively.
