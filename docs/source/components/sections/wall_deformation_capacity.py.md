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

Data: register keys `ji2023.*` (167: specimens, Tables 1, 3, 4, 5, model constants, MVLEM-3D and FSAM parameters), `shegay2019.*` (266 after the 2026-12-04 complete read).
Added from the full Shegay equations and tables: `buckling_kd_max` (Eq. 6, 7: Kd_max = eps_sc/(2 eps_y), eps_sc = 3 (s/db)^-2.5; gives 22.3, 12.8, 8.1 at s/db 4, 5, 6 against the printed 22.0, 12.6, 8.0, tested within 2 %; it does NOT depend on c/Lw), `plastic_rotation_from_kd` (Eq. 9), `asce41_plastic_rotation` (Table 1, confined 0.020 to 0.012 and unconfined 0.015 to 0.005 between c/Lw 0.18 and 0.45), `aci318_drift_limit`, `crowe_kd`, `nzs3101_lp`, `nz_assessment_lp`, `nz_k`, `nz_lsp`, `classify_plastic_hinge` (Table 3 s/db), and `load_database_A1` (71 walls, `LITERATURE/Components/shegay2019_table_A1.csv`).
Database check: P/(Ag f'c) and M/(V Lw) statistics match printed Table 2; Lw/tw mean (9.97 vs 10.8) and s/db minimum and mean (2.6 and 6.85 vs 1.8 and 6.4) DIFFER and are kept as transcribed (DIFFERS_DOCUMENTED, tested). 
Not reproduced: the Table 5 accuracy statistics are reported as constants through `shegay_prediction_accuracy` and `shegay_trend_stats`, not recomputed from the database; Ji's neutral-axis depth (not printed, so the 1.24 % and 1.82 % predictions are only checked for mutual consistency), and the TSW2 compression-direction prediction of 2.89 % (c not printed).
Tests: `tests/test_wall_and_concrete_literature_20261203.py`, `tests/test_chang_mander_shegay_mander_full_20261203.py`.

## Shegay Table 5 in code (2026-12-03)
`shegay_prediction_accuracy(method, detailing)` returns the Table 5 mean accuracy, COV (percent) and percentage under-predicted for nz_assessment, asce41, proposed_assessment, nzs3101 or proposed_design, for ductile or nominally/limited ductile walls. `expected_experimental_kd(predicted, method, detailing)` multiplies a predicted curvature ductility by the mean accuracy. These are statistics of the paper's test database, so they are comparison aids, not design factors.

## Ji 2023 TSW2 neutral-axis depth
Not derivable: the implied c of Eq. 5 needs the extreme-fibre compressive strain, which is printed for TSW1 and TSW3 only, and an independent section analysis needs the boundary-element bar layout and confined-concrete parameters, which the paper does not print in full. TSW1 and TSW3 are tested; TSW2 stays a documented gap.

## Shegay 2019 complete read (2026-12-04)
All 101 pages of the supplied accepted-manuscript PDF (tracked-change copy p. 2-35, clean copy p. 36-65, Table A1 and the figure pages) were read; Tables 1-5 and Eqs. 1-9 were checked on page images. Crossref confirms title, four authors, 2019-08 and Earthquake Spectra 35(3) 1189-1212. The PDF is the "PREPRINT", not the journal pagination.

| Function | Paper | Note |
|---|---|---|
| `plastic_rotation_from_displacement` | Eq. 1, Fig. 3 | delta_y = phi_y heff^2/3 and theta_p = (delta_u - delta_y) / (heff - (0.5 Lp - Lsp)); returns both |
| `kd_from_plastic_rotation` | Eq. 9 inverse, Table 1 note | Kd = theta_p/(Lp phi_y) + 1 |
| `kd_from_asce41_rotation`, `asce41_equivalent_kd` | Eq. 2 | Kd = theta_p/eps_y + 1 for Lp = 0.5 Lw; used for the ASCE 41-17 comparison (confined 10.52 to 6.71, unconfined 8.14 to 3.38 at eps_y 0.0021) |
| `curvature_capacity_concrete`, `curvature_capacity_buckling` | Eqs. 3, 5 | phi_cap = eps_cm / c and eps_sc / Lw; Eq. 4 and Eq. 6 are these divided by 2 eps_y / Lw |
| `shegay_trend_line` | Figs. 4, 5 | printed least-squares lines of experimental Kd against c/Lw, s/db and Vu/(Ag sqrt(f'c)); rounded coefficients, 2019 database only |
| `shegay_trend_stats` | Table 5 | R2 and standardized gradient m of accuracy against c/Lw, s/db, shear stress (60 values) |
| `kd_from_database_wall` | Eqs. 1, 9, Table 1 | APPROXIMATE Kd of a Table A1 wall (NZS 3101 Lp, heff = M/(V Lw) Lw, eps_y cap 0.0021); the Fig. 4a line is reproduced only roughly (about 21 - 24 c/Lw, R2 0.24 against 24 - 29 c/Lw, R2 0.33) because per-wall eps_y, fy and db are not in Table A1 |

Registered (`shegay2019.*`, 266 keys in total, every one tagged with one provenance class): Eq. 1, 2 and 4 constants, the exclusion criterion fu/fy 1.15, the Dhakal and Fenwick dataset counts (7 Ductile of which 4 coupled or dual, 20 Nominally Ductile), shear-stress limits 0.8 (ACI) and 0.7 to 1.0 (NZS) sqrt(f'c), Fig. 1 insets (shear span 4.6 and 2.5), Fig. 4 and 5 trend lines (a, b, R2, m), Fig. 7 envelope strains, Table 5 R2 and m, discrepancies, and a derived group-size plausibility check.

Documented discrepancies (both numbers kept, table value used by the accessors): text COV of the NZ Assessment Guideline for Ductile walls 20 percent against 22 percent in Table 5 and Fig. 6; Fig. 6 R2 0.16 and 0.01 against Table 5 0.17 and 0.1 (c/Lw) in the panel that carries the NZ Assessment data (printed first in row 2 under the caption (e); the panels captioned (a) and (e) of the two rows look swapped and row 2 has two captions (e)); Fig. 11c Ductile m -0.14 against Table 5 -0.16; Table 4 Kd_max 12 at s/db 5 against 12.6 (text) and 12.8 (Eqs. 6-7), and printed 22.0 and 8.0 against 22.3 and 8.1; NZS 3101 overestimated-wall count 20 printed against about 17.7 to 17.9 implied by Table 5 percentages, assuming that "% walls under-predicted" means the text's overestimated walls and group sizes of 32 to 33 / 38 to 39 (not printed, plausibility only). The earlier note that the text quotes m = 0.1917 was a tracked-change artifact (struck 0.19 beside inserted 0.17) and is corrected; likewise the first copy of Table 3 shows the struck "at or above 10" and "6 to" beside the final "No limit" and "at or below 10".

Applicability to the thesis walls: not applied. The limits come from 71 isolated rectangular, T and barbell flexural wall tests (61 rectangular) under constant axial load and pseudo-static unidirectional loading, with M/(V Lw) of at least 1.5, drift capacity at 80 percent of peak strength, and plane-section neutral-axis depth c at extreme-fibre strain 0.004. The thesis walls are two 12 m wall lines with openings (coupled-type response, perforated sections, not isolated cantilevers), have no verified boundary-element hoop schedule, no c/Lw or s/db, and the NLTHA wall model is FSAM/MVLEM-based; therefore no Table 4 limit is a pass or fail criterion for them. Use only as a literature screening comparison once the real boundary-element reinforcement and neutral-axis depth are available. Shear-stress demand above 0.5 sqrt(f'c) (MPa) is sparsely represented in the database (paper, Conclusion 4).
Tests: `tests/test_shegay_2019_full_l073_20261204.py`.
