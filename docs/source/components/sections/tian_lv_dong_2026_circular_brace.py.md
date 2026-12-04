# tian_lv_dong_2026_circular_brace.py

[REF L049] Tian, Lv and Dong (2026), *A Time-Aware BiLSTM-PSO-SVR Framework for Predicting the Hysteretic Response of Circular Steel Tube Braces*, Buildings 16(18), 3751, doi:10.3390/buildings16183751. Read in full 2026-12-04: all 19 pages by text layer (`pdftotext -layout`); page images were also viewed for pp. 3-6, 10-13 and 15 (Figs. 1-8, Eq. 1 and Eqs. 2-6 typesetting, Table 4 continuation); pp. 1-2, 7-9, 14 and 16-19 (front matter, introduction, Table 3 and 4 text, Sec. 3.2-3.5, discussion, conclusions, references) by text layer only, with Tables 3 and 4 parsed and recomputed (below). Register keys `tian2026.*` (496 keys, source `L049`).

## Applicability (read this first)
REFERENCE / BACKGROUND ONLY. The paper trains recurrent networks and an RBF-SVR on 1800 OpenSees curves of pin-ended circular steel tube braces; the only experimental link is one qualitative, graphical comparison with one test (Black et al. Pipe4 x 0.237). A data-driven surrogate is not an NLTHA production input. No production module imports this one (tested), no brace card, default or run option changed, and nothing here is project calibration or engineering acceptance. The trained models, the database and the optimum PSO result (C, gamma) are not published, so the surrogate cannot be reproduced.

What carries to the thesis (definitions only): the agreement metrics of Eqs. 2-6 (R2, MSE, RMSE, Ek, Rk2) for any simulation or surrogate comparison; the discipline of splitting at the level of whole response curves and fitting the scaler on training data only (relevant only if a surrogate is ever built); the circular-tube slenderness and D/t arithmetic that reproduces Table 3; and the printed circular-tube Steel02, Fatigue m and Eq. 1 values as one more published parameter set. The thesis brace section type is not asserted here: the Eq. 1 set applies to circular tubes only and is different from the rectangular-HSS set (L090) and the Uriz specimen example (L053) in `steel_brace_models.py`; the single-source rule forbids mixing them in one brace, and no third option was added to that module.

What does not carry: the Table 4 and Table 5 metric values (they describe predictions of the authors' own simulated data on one reused test subset, with one seed), the peak-error plots, and any statement about the fused hybrid curve (the paper reports no scalar metric for it, Sec. 3.5).

## Contents
- Section arithmetic: `diameter_to_thickness`, `radius_of_gyration_mm`, `tube_slenderness`, `table3_sections` (60 printed rows).
- `fatigue_reference_strain_circular` (Eq. 1), `steel02_fatigue_card` (printed Steel02 and Fatigue m).
- Metrics: `mean_absolute_error` (named, not printed), `mean_squared_error` (Eq. 3), `root_mean_squared_error` (Eq. 4), `coefficient_of_determination` (Eq. 2), `peak_mean_squared_error_ek` (Eq. 5), `peak_squared_correlation_rk2` (Eq. 6).
- Preprocessing: `sliding_windows`, `n_windows`, `curve_split_counts`, `fit_minmax`, `apply_minmax`.
- Tables: `database_counts`, `table4_names`, `table4_metrics` (also the Table 5 tBiLSTM row), `rmse_from_mse_deviation`.

## Page and item coverage
| Pages | Content | Read as |
|---|---|---|
| 1-2 | abstract, introduction, objectives, Sec. 2.1 workflow | text |
| 3 | Fig. 1 workflow, Sec. 2.2 model, Fig. 2, Steel02 values | text + image |
| 4 | Eq. 1, Sec. 2.3 validation specimen, Sec. 2.4 start | text + image |
| 5 | Fig. 3 (test against simulation, qualitative), Table 1, loading categories | text + image |
| 6 | Fig. 4 (ground motion, ATC-24 sketch, random displacement history) | text + image |
| 7-8 | Sec. 2.5 database, Tables 2 and 3 (60 rows) | text; every row recomputed |
| 9-10 | Sec. 2.6 training procedure, Table 4 (36 rows), Fig. 5 | text (p. 10 also image); every row recomputed |
| 11 | Sec. 2.7 time-aware index, Table 5, Fig. 6 | text + image |
| 12 | Sec. 2.8 SVR/PSO, Fig. 7 | text + image |
| 13 | Savitzky-Golay fusion, Eqs. 2-6, Sec. 3.1-3.2 start | text + image |
| 14 | Sec. 3.2-3.5 | text |
| 15 | Fig. 8, discussion | text + image |
| 16-17 | discussion limits, conclusions (1)-(6) | text |
| 17-19 | funding, abbreviations, references 1-44 | text (references not verified against Crossref in this task) |

## Registered (provenance class is the first words of each key's meaning)
- DIRECT_PUBLISHED: model (8 subelements, 5 points, 12 x 4 fibers, L/1000), Steel02 b 0.005, R0 24, cR1 0.925, cR2 0.250, a1-a4 0.020/1.000/0.020/1.000, Fatigue m -0.300, parallel elastic 0.200 MPa, Eq. 1 coefficients, validation specimen (3.07 m, slenderness 80, Fy 328 MPa), Table 1 and loading scales (0.4 g, 0.5), database factors and counts (3 lengths, 3 Fy, E 200 GPa, 60 sections, 540, 1620, 180, 1800), Table 2 limits, Table 3 (60 x D, t, D/t, lambda), training settings (window 40, stride 1, padding 39, 8:2, 10 percent, seed 42, 200 epochs, patience 10, batch 64), Table 4 (36 x 4), Table 5 (tBiLSTM), PSO/SVR settings (C 1-500, gamma 0.001-0.01, swarm 10, 20 iterations, 12 peak indices, RBF), Savitzky-Golay (order 2, window 7), named example braces.
- DERIVED_FROM_PUBLISHED: curve counts 360/1440/144/1296, one window per point, 60 random curves per Fy, implied r of the validation specimen (38.375 mm), implied test variance of BiLSTM-128n.
- Not registered: values read off plots (Figs. 3, 5, 6, 7, 8 are qualitative here; Table 4 holds the numbers), the unpublished optimum C and gamma, the SVR scalar metrics (not printed as numbers), the ATC-24 amplitudes (sketch only), references.

## Paper-internal inconsistencies (recorded, none resolved; `tian2026.discrepancy.*`)
1. Table 4, LSTM-2h4n: RMSE printed 402.93 kN but sqrt(MSE) = sqrt(161,626.57) = 402.03 kN. The other 35 rows (and the Table 5 row) agree with sqrt(MSE) to better than 0.01 percent in squares, while MSE and R2 of that row are consistent with the other rows. Kept as printed; probable digit transposition.
2. Fig. 4a: ordinate labelled m/s2 but the trace peaks near 0.29, equal to the PGA printed in g in Table 1 (0.286 g).
3. Fig. 7c axes read mean squared error and mean coefficient of determination while Sec. 2.8 and 2.9 name Ek and Rk2; Ek has the form of MSE (Eq. 3) over m peak samples and Rk2 (Eq. 6) is a squared Pearson correlation, not the Eq. 2 R2 (an affine prediction gives Rk2 = 1 but R2 below 1).
4. Eq. 2: the denominator carries an index on the mean (ybar_i); the constant mean defined beside it is meant.

## Other limits stated or found (not numeric keys)
- The slenderness limit used to screen sections is not printed (Table 2 gives only D/t limits 38/40/40/42); whether those D/t limits were scaled with Fy is not stated. All Table 3 rows have D/t of at most 27.50.
- Fig. 2a draws rotational-spring symbols at both ends while the text says pin-ended; spring stiffness is not printed.
- The same test subset compared all 36 configurations (the paper says so itself), one seed, no unseen loading history, and no isolation of the index versus bidirectionality versus the protocol structure; Eq. 1 cites no source and no validity range.
- Table 3 check: all 60 rows have D/t equal to D/t of the printed D and t (to rounding) and lambda equal to l/r with r = sqrt(D^2 + (D - 2t)^2)/4 and k = 1 (largest deviation 0.0044). The radius formula is not printed in the paper; it is the exact radius of gyration of a hollow circular section and reproduces every row.
- Validation check: with a standard 4.5 in outer diameter (ASSUMED here, not printed) and 0.237 in wall the specimen gives 80.07, matching the printed slenderness 80; tested with a tolerance of 0.08.

Tests: `tests/test_tian_lv_dong_2026_l049_20261204.py`.
