# wall_deformation_capacity.py

Deformation-capacity formulae of Shegay et al. (2019, Earthquake Spectra 35(3), L073) and Ji et al. (2023, EESD, L008, T-shaped walls at axial ratio 0.19). Comparison and screening only; nothing is applied to the building model, and a formula result is not engineering acceptance.

| Function | Paper | Note |
|---|---|---|
| `shegay_eps_cm`, `shegay_kd_max` | Table 4 | eps_cm 0.018 / 0.014 (Ductile, probable / lower bound), 0.012 / 0.008 (Nominally and Limited Ductile); Kd_max 22 for s/db at or below 4, 12 at or above 5, linear between |
| `shegay_curvature_ductility` | Eq. 8 | Kd = eps_cm / (2 eps_y c/Lw) capped by Kd_max; eps_y capped at 0.0021 per the Table 1 notes (applying the cap to Eq. 8 is this module's reading) |
| `moyer_kowalsky_eps_sc` | Eq. 7 | 3 (s/db)^-2.5 |
| `nz_eps_cm`, `nz_eps_sm` | Table 1 | NZ Assessment Guideline limits used for comparison |
| `yield_drift`, `drift_limit_compression`, `drift_limit_tension` | Ji Eqs. 4-5 | Segura-Wallace limits; alpha eps_cu = 0.05 when no measured strain is given |
| `implied_neutral_axis_depth` | Ji Sec. 3.4 | the paper does not print c; the 1.24 % (TSW1) and 1.82 % (TSW3) predictions imply the same c within 5 %, which the test checks |
| `adebar_effective_stiffness_bounds` | Ji Fig. 9 | upper 0.6 + n (<= 1), lower 0.2 + 2.5 n (<= 0.7) |

Data: register keys `ji2023.*` (167: specimens, Tables 1, 3, 4, 5, model constants, MVLEM-3D and FSAM parameters), `shegay2019.*` (35).
Added from the full Shegay equations and tables: `buckling_kd_max` (Eq. 6, 7: Kd_max = eps_sc/(2 eps_y), eps_sc = 3 (s/db)^-2.5; gives 22.3, 12.8, 8.1 at s/db 4, 5, 6 against the printed 22.0, 12.6, 8.0, tested within 2 %; it does NOT depend on c/Lw), `plastic_rotation_from_kd` (Eq. 9), `asce41_plastic_rotation` (Table 1, confined 0.020 to 0.012 and unconfined 0.015 to 0.005 between c/Lw 0.18 and 0.45), `aci318_drift_limit`, `crowe_kd`, `nzs3101_lp`, `nz_assessment_lp`, `nz_k`, `nz_lsp`, `classify_plastic_hinge` (Table 3 s/db), and `load_database_A1` (71 walls, `LITERATURE/Components/shegay2019_table_A1.csv`).
Database check: P/(Ag f'c) and M/(V Lw) statistics match printed Table 2; Lw/tw mean (9.97 vs 10.8) and s/db minimum and mean (2.6 and 6.85 vs 1.8 and 6.4) DIFFER and are kept as transcribed (DIFFERS_DOCUMENTED, tested). 
Not reproduced: Table 5 accuracy statistics (held as constants only), Ji's neutral-axis depth (not printed, so the 1.24 % and 1.82 % predictions are only checked for mutual consistency), and the TSW2 compression-direction prediction of 2.89 % (c not printed).
Tests: `tests/test_wall_and_concrete_literature_20261203.py`, `tests/test_chang_mander_shegay_mander_full_20261203.py`.

## Shegay Table 5 in code (2026-12-03)
`shegay_prediction_accuracy(method, detailing)` returns the Table 5 mean accuracy, COV (percent) and percentage under-predicted for nz_assessment, asce41, proposed_assessment, nzs3101 or proposed_design, for ductile or nominally/limited ductile walls. `expected_experimental_kd(predicted, method, detailing)` multiplies a predicted curvature ductility by the mean accuracy. These are statistics of the paper's test database, so they are comparison aids, not design factors.

## Ji 2023 TSW2 neutral-axis depth
Not derivable: the implied c of Eq. 5 needs the extreme-fibre compressive strain, which is printed for TSW1 and TSW3 only, and an independent section analysis needs the boundary-element bar layout and confined-concrete parameters, which the paper does not print in full. TSW1 and TSW3 are tested; TSW2 stays a documented gap.
