# Edit evidence: second 18-PDF upload (2026-12-09)

- Model: UNKNOWN (not observed). Preflight acknowledged (32 supports + 44 shear-wall mesh points; 1.0D+1.0L gravity separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched).
- Status: SOURCE_CHECKED only; no native run; no model default changed.

## Findings
- 12 of the 18 PDFs are new relative to the last batch and all were already indexed (L150-L161); six were repeats (L145, L146, L147, L148, L162, L163).
- Only L158 (OpenSees NVD frames) carries damper-brace modelling relevant to the FVD K rule; L155 gives wall mesh settings. The rest are wall, hazard or bridge papers with no thesis component values read.

## Changes
- `verified_source_values.py` Task 19: 13 direct keys (`l158.*`, `l155.*`). The earlier placeholder key `l158.damper.k_rule` was removed (a fake 1.0 value); Eq. 15 is now `l158_rho` in `modelling_validation_literature.py`, tested by residual, rigid-brace limit and monotonicity.
- `tests/test_batch2_component_values_20261209.py` (written first; 4 failed, then pass).
- Index depth notes on L158 and L155; registers, code map and remaining-literature list regenerated.

## Tests
4538 pass; failures only tkinter-import tests (3) plus test_linear_th_directional_autofill (pre-existing).

## Not done
Workbook not regenerated; L152, L154, L156, L157, L159-L161 not read for values this pass; workbook not regenerated.
