# birrell_2021_gmp_steel.py

[REF L003] Birrell, Astroza, Carreno, Restrepo and Araya-Letelier (2021), *Bayesian parameter and joint probability distribution estimation for a hysteretic constitutive model of reinforcing steel*, Structural Safety 90, 102062, doi:10.1016/j.strusafe.2020.102062. Read in full 2026-12-04: all 14 pages by text layer (`pdftotext -layout`) and every page as an image (equations, Figs. 1-11, Tables 1-12; the typeset Eqs. 2, 7 and 8 and the Table 9 matrix were checked on the image because the text layer garbles exponents and brackets). Register keys `birrell2021.*` (948 keys, 7 discrepancy keys, source `L003`).

## Applicability (read this first)
REFERENCE / SENSITIVITY BACKGROUND ONLY. The paper calibrates the Giuffre-Menegotto-Pinto law (OpenSees Steel02) by Metropolis-Hastings on 36 cyclic tests of 9 mm machined #4 ASTM A615 / A706 Grade 60 coupons (three mills, four low-rate and two high-rate strain histories, strain limited to +-5 percent, L/D = 2 so no buckling) and proposes a grade-specific multivariate-normal distribution of Fy, E, b, cR1, cR2, a1, a3 with one correlation matrix (Table 9).

* It has no ground-motion, record-selection, spectral-matching or collapse content, so nothing is applicable to the thesis' 8 matched records (6 near-field, 2 far-field, Soil C, NBC 105:2025) or to their scaling.
* The thesis NLTHA is deterministic; no run samples Steel02 parameters, so the joint PDF is not used. The means are for US Grade 60 steel, not for the Fe500 / Fe500D bars of the building, and are not a project calibration. No Steel02 card, default, option or `carreno.*` value changed; no production module imports the new module or reads `birrell2021.*` (tested).
* They are one more published Steel02 parameter set next to Carreno et al. 2020 Table 12 (`carreno.*`, L091). Differences (A615: Fy 512 against 480 MPa, b 0.023 against 0.02, cR2 0.093 against 0.08; A706: b 0.018 against 0.012, a1 and a3 equal to 0.039 and 0.029; both fix R0 = 20) are recorded in `tests/test_birrell_2021_gmp_steel_l003_20261204.py`, never merged into one component (single-source rule).
* What carries over: the equations as hand-checkable functions (Eqs. 2-8), RRMSE (Eq. 10), the input-output correlation (Eq. 9), Janon's Sobol estimator and the N = n (k + 2) cost, the Vats minimum effective sample size, `Sigma = sigma C sigma^T`, and the published spread as a bound on mill-to-mill variation of a Grade 60 card. They would support a sensitivity study of a Steel02 card only if one is requested.
* What does not carry: Fe500 / Fe500D values; nominal-area (unmachined) bars (the paper says machined E is slightly high for nominal areas); buckling and fatigue; any probabilistic sampling in the thesis workflow. The proposed normal law is not truncated: A615 a3 (c.o.v. 51 percent) gives a negative draw with probability 2.5 percent (`probability_negative`), and the paper does not say how that is handled.

## Contents
- Constitutive law: `normalized_strain` (Eq. 3), `normalized_stress` (Eq. 4), `gmp_normalized_stress` (Eq. 2), `plastic_range_xi` (Eq. 6), `bauschinger_curvature` (Eq. 5), `asymptote_shift_tension` / `asymptote_shift_compression` (Eqs. 7, 8, a2 = a4 = 1 as fixed in the paper).
- Statistics: `rrmse_percent` (Eq. 10), `io_correlation` (Eq. 9), `sobol_evaluation_count`, `janon_estimator` (Eq. 19), `sobol_total_index` (Eq. 20), `vats_min_ess`, `chain_sample_count`.
- Distribution: `table9_mean`, `table9_cov`, `table9_correlation_matrix`, `covariance_from_correlation`, `proposed_mvn`, `sample_proposed_mvn`, `probability_negative`, `reference_us_grade60_mean_set` (R0 = 20, a2 = a4 = 1), `table12_rrmse`, `table6_group_means`.

## Page and item coverage (14 of 14 pages)
| Page | Content | Read as |
|---|---|---|
| 1 | abstract, introduction start | text + image |
| 2 | Table 1 (chemistry), introduction, Sec. 2.1, Fig. 1 (strain histories) | text + image |
| 3 | Sec. 2.2-2.3, Table 2, Sec. 3, Eqs. 1-5, Fig. 2, Table 3 | text + image |
| 4 | Eqs. 6-8, Fig. 3 (LSA, GSA), Sec. 4, Table 4 | text + image (Eqs. 7, 8 from image) |
| 5 | Table 5 (C67), Eq. 9, Sec. 4.1-4.2, Fig. 4 | text + image |
| 6 | Fig. 5 (mESS), Sec. 4.3.1, Fig. 6 (C67 joint posterior) | text + image, Fig. 6 coefficients zoomed |
| 7 | Table 6, Fig. 7, Sec. 4.3.2-4.3.3, Sec. 5 | text + image |
| 8 | Fig. 8 (correlations of 36 posteriors), Table 7, Sec. 5.1 | text + image |
| 9 | Table 8, Table 9 (MVN and matrix), Tables 10, 11, Sec. 5.2 | text + image |
| 10 | Table 12, Eq. 10, Fig. 9 (proposed A615 samples) | text + image, Fig. 9 coefficients zoomed |
| 11 | Figs. 10, 11 (predictions), Sec. 5.3 | text + image |
| 12 | Sec. 5.4, conclusions, acknowledgements | text + image |
| 13 | Appendix A, Eqs. 11-19 | text + image |
| 14 | Eqs. 21, 22, references 1-41 | text + image (references not individually verified) |

## Registered (provenance class is the first words of each key's meaning)
- DIRECT_PUBLISHED: test programme (36 coupons, 6 groups, 3 mills, 250 mm, 9 mm, 18 mm, rates 0.001 and 0.02 per s, 256 Hz, +-5 percent); Table 1 (65 numbers; the B6 vanadium dash is not registered); Table 2 (30); model constants (exponent 0.8, a2 = a4 = 1, R0 = 20, 10 / 8 / 7 parameters); Table 3 (32); text-quoted sensitivity levels (12); Table 4 (14) and MCMC settings (3 chains, 17000, 2000, 45000, mESS 2880, likelihood 10 percent); Table 5 for C67 (42); Table 6 (96); Tables 7 and 8 (140); Table 9 (28 means and c.o.v., 21 correlations); correlation coefficients printed in Figs. 6 and 9 (21 each); Tables 10 and 11 (288); Table 12 (72 and 4 averages); Sec. 5.4 range statements.
- DIGITIZED: the end of the time axes of Fig. 1 (600 s and 15 s), axis ticks and not stated durations.
- DERIVED_FROM_PUBLISHED: L/D = 2, 18 monotonic coupons, 36 cyclic datasets, Vats minimum mESS 2879.2 (rounds up to the printed 2880).
- Not registered: curves read off Figs. 3, 4, 5, 7, 10, 11 (qualitative here; the tables hold the numbers), references, the Sobol sample sequences.

## Paper-internal inconsistencies (recorded, none resolved; `birrell2021.discrepancy.*`: 6 paper-internal, 1 ambiguous label (item 5); item 8 is a noise note)
1. Table 5, fifth row: labelled cR1 like the fourth row, but 0.092 (0.073 to 0.112) is cR2 (Figs. 4 and 6 axes, Table 6 magnitude).
2. Table 9, E: printed 206 under an MPa header; Tables 7 and 8 print 206686 and 205795 MPa. It is 206 GPa.
3. Sec. 5.3 text names b - a3 among the moderate correlations; the proposed matrix and Fig. 8 give 0 for b - a3 and -0.3 for b - cR2 (only coupon C67 shows -0.57).
4. Sec. 5.4 text: uncorrelated range 10.6 to 18.2 percent (A706) and up to 19.2 (A615); Table 12 holds 10.5 to 17.5 and 19.1. The correlated ranges (8.7 to 17.3 and 7.5 to 16.0) agree.
5. AMBIGUOUS LABEL, possible inconsistency (not proven): Sec. 5.3 defines five cases (AB4567, AC4567, BC4567, ABC456, ABC456789) but Tables 10 and 11 show four pairs with coupon numbers omitted, so their ABC may be ABC456 rather than the proposed ABC456789 of Table 12; Sec. 5.4 does call them the proposed PDF. None of the 36 rows has ABC and NABC equal to Table 12 Proposed and Uncorrelated (up to 1.8 and 2.8 percentage points; A615 averages 11.9 and 12.4 against 12.4 and 14.3). Table 12 agrees with the panel values read on the page images of Fig. 10 (15 panels, A64 to C68) and Fig. 11 (A64 to A68); Tables 10 and 11 were not found to agree.
6. Sec. 5.1 lists R0 among the lognormal-prior parameters while Table 4, Sec. 4.3.2 and the seven-parameter statement fix R0 at 20.
7. Tables 3 and 4: a1 and a3 prior c.o.v. printed as 375 and 500 percent, implying a standard deviation (0.15 for a1) far above the mean and the printed bounds; 37.5 and 50 percent would fit. Kept as printed.
8. Not a paper inconsistency: Fig. 9 sample correlations (300 draws) differ from the matrix used for sampling (Fy - E 0.19 against 0.3, b - cR2 -0.36 against -0.3); sampling noise, registered as `birrell2021.note.table9_fig9_fy_E_sample_correlation_gap`, not as a discrepancy.

## Other checks and limits (not numeric keys)
- Table 2: Fu/Fy equals the printed ratio for all six rows (largest rounding gap 0.006).
- Table 9 means equal the average of the three Table 6 group means of each grade (Fy within 1 MPa, E within 1000 MPa, others within 0.0016; a1 of A615 0.0343 against printed 0.035 and b of A706 0.0173 against 0.018 are the largest gaps) and equal the ABC456789 columns of Tables 7 and 8 (E is 206686 / 205795 MPa there).
- The Table 9 matrix is symmetric, unit-diagonal and positive definite (smallest eigenvalue 0.059), so `Sigma = sigma C sigma^T` is usable.
- Table 12 averages (12.4, 14.3, 11.6, 13.7) are the means of its 18-row columns; correlated sampling is lower than uncorrelated for all 36 coupons.
- The carbon-equivalent formula of Table 1 is not printed; the ASTM A706 formula is ASSUMED in the test and reproduces the printed CE within 0.035.
- Monotonic Fy of machined coupons (Table 2, 430 to 537 MPa) differs from the cyclic-posterior group means (Table 6, 412 to 529 MPa, group C7 412 against monotonic 522).
- The Vats minimum-ESS formula is not printed in the paper; the registered 2879.2 reproduces the printed 2880 for p = 7, confidence 0.99, relative precision 0.1.

Tests: `tests/test_birrell_2021_gmp_steel_l003_20261204.py`.
