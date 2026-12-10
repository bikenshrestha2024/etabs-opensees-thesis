# Edit evidence: re-uploaded 18 PDFs, read of the previously unread papers (2026-12-09)

- Model: UNKNOWN (not observed). Preflight acknowledged (32 supports + 44 shear-wall mesh points; 1.0D+1.0L gravity separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched).
- Status: SOURCE_CHECKED only; no native run; no model default changed.
- The 18 uploads are byte-identical (SHA-256) to the indexed L145-L163 files; no new index rows.

## Changes
- `verified_source_values.py` Task 20: 11 keys (`l152.*`, `l154.*`, `l157.*`).
- `modelling_validation_literature.py`: `l154_tensile_softening_stiffness`, `l154_eps20`, `l154_eps_u_regularized`, `l154_b_geometric`, `l154_shear_spring_k` (L154 Eq. 1-4 and the 0.8 Ag shear spring).
- `tests/test_batch3_wall_regularization_20261209.py` (written first; 9 failed, then pass).
- Index depth notes on L152, L154, L156, L157, L159, L160, L161.

## Limits
Passages read as text, not the full papers. Equations transcribed from extracted PDF text; Eq. 2 checked by its limiting behaviour only. L154 and L152 model walls with fibre or MVLEM elements, not the thesis SFI_MVLEM_3D shell wall.
