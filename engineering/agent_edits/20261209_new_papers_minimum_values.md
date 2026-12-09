# Edit evidence: 20-paper batch, minimum NLTHA values (2026-12-09)

- Model: UNKNOWN (not observed in this session).
- Preflight acknowledged: 32 supports plus 44 shear-wall mesh points; full gravity 1.0D+1.0L separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched.
- Status: SOURCE_CHECKED only. No ETABS or OpenSees run. No model default changed.

## Changes
- `components/sections/verified_source_values.py`: Task 18, 12 keys (`odabasi2021.*`, `donaire2026.*`): damping pairs, five integration points, HHT tolerance, fck/fyk/fym factor, one DERIVED cracked-stiffness ratio, one DOCUMENTED_DISCREPANCY (L140 dead + 25 % live mass vs the thesis gravity and Table 5-1 seismic weight).
- `tests/test_new_papers_minimum_values_20261209.py` (written first; 6 failed, then pass).
- `LITERATURE/MASTER_LITERATURE_INDEX.csv`: depth notes on L140 and L145. The 19 DOIs of the batch were already indexed (L130-L149); none added twice.
- Regenerated: verified-values register, literature-code map.

## Read depth (honest)
Modelling passages of Odabasi (L140), Donaire-Avila (L145), Budak (L139, earlier) read as text. Dorrinia (L144): lumped-hinge MIDAS model, no usable OpenSees values. Hazard and SSI papers: no component values. Li, Romano, Shahnazaryan, Vargas, Cantagallo parameter tables not read for values.

## Tests
Suite: 4534 passed, 3 failed (tkinter import: test_visual_workbench_reference_metrics, verify_expanded_workbench_tabs, verify_exploratory_options), plus test_linear_th_directional_autofill failing before this change.

## Not done
Native-run items (BRB/FVD sizing, brace grade, Rayleigh/P-Delta ratio); workbook not regenerated this pass.
