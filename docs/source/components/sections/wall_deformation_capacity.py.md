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
Not reproduced: Shegay Kd_max = 22 and 12 from eps_sc (they depend on c/Lw, the table values are used), the database Table 2 statistics and Table 5 accuracy, the ASCE 41 plastic-rotation table (column assignment lost in text extraction), and the TSW2 compression-direction prediction of 2.89 % (c not printed). Shegay was read in part (comparison with existing limits, strain-limit model, reinforcement limit, model summary, conclusions); the appendix database was not transcribed.
Tests: `tests/test_wall_and_concrete_literature_20261203.py`.
