# damped_outrigger_literature.py — source documentation

**Python source:** [components/sections/damped_outrigger_literature.py](../../../../components/sections/damped_outrigger_literature.py)
**Values:** `components/sections/verified_source_values.py` (blocks `chen2010`, `smith2007`, `malik2023`, `lin2018`, `saxena2022`, `korkmaz2026`, `guerrero2025`, `xing2021`)
**Tests:** [tests/test_damped_outrigger_literature_20261203.py](../../../../tests/test_damped_outrigger_literature_20261203.py), [tests/test_xing2021_l034_20261204.py](../../../../tests/test_xing2021_l034_20261204.py)

## What it does
Closed-form relations and printed numbers from eight papers (seven read in full on 2026-12-03, Xing 2021 on 2026-12-04), callable from any module. [REF L033 Chen 2010 Eqs. 11, 50, 51] [REF L017 Malik and Kolay 2023 Eqs. 1, 3-5] [REF L056 Lin 2018 Eqs. 3, 14-19] [REF L010 Korkmaz 2026 Eq. 5, 6, Table 4, Table 5] [REF L012 Guerrero 2025 Eqs. 5-16, Tables 2, 5] [REF L001 Smith and Willford 2007] [REF L058 Saxena 2022 Eqs. 3-4]

| Paper | Functions |
|---|---|
| L033 Chen | `chen2010_xi_max`, `chen2010_c_opt`, `chen2010_damper_coefficient` |
| L017 Malik | `malik2023_p`, `_chi1`, `_maxwell_equivalent`, `_beta_alpha`, `_energy_equivalent_C`; register consumers (added 2026-12-05): `malik2023_optimal_ranges`, `_check_parameters`, `_series_delta` |
| L056 Lin | `lin2018_kb`, `_kg`, `_Sbc`, `_R`, `_yield_rotation`, `_ud_y_from_theta`, `_equivalent`, `_Dh`, `_Rdb_target`, `_column_design_force` |
| L010 Korkmaz | `korkmaz2026_fvd_force`, `_lambda`, `_xi_eq`, `_supplemental`, `_xi_linear_braced`, `_xi_nonlinear_braced` |
| L012 Guerrero | `guerrero2025_cumulative_ductility`, `_adjustment_factor_bounds`, `_Ptu_Pcu`, `_fatigue_capacity` (M1-M4), `_miner_damage` |
| L001 Smith | `smith2007_force`, `smith2007_failure_check` |
| L034 Xing (2021, `xing2021_*`) | `kc`, `kt`, `keq_or1`, `ceq_or1`, `beta`, `ovd1`, `kb`, `kBe`, `obrb1`, `S1`, `omega0`, `omega_d`, `omega_B`, `ool`, `odp_omega0`, `odp_roots`, `gamma_cd`, `Cd_from_gamma`, `gamma_Fy`, `Fy_from_gamma`, `clough_penzien_psd` |
| L058 Saxena | `saxena2022_outrigger_heights`, `saxena2022_factors` |

## Rules
- One paper per component: do not take Chen's optimum with Malik's ranges inside the same damper. The source ledger (`source_purity.py`) is unchanged by this module.
- Units m, kN, s, MPa. Table 4 damping coefficients are printed in kN (s/m)^a and stored as printed (unit `1`); convert with `damping_coefficient`.
- Nothing here edits a model. These are checks and design-range references.

## What was checked
Limiting cases (alpha = 1 gives beta = 1 and lambda = pi; Maxwell limits; Lin Eq. 15 identity and Eq. 16 round trip; Guerrero M1 solves its own equation; Saxena Appendix B row M_PFD gives 1.30, 0.33, 0.34 as printed). Korkmaz Figure 7 values (E_D 10.0499, E_S 2.4441) reproduce the printed 32.72 %.

## Limits and paper-internal inconsistencies
- Smith prints alpha 0.4-2.0 in Section 2 and 0.1-2 in Section 5.9: both are in the register (`smith2007.alpha_min` and `_sec5_9`).
- Lin Section 2.5: printed Ny 12368 kN does not equal kd x ud_y (12636 kN) nor 345 MPa x 48576 mm2 (16759 kN). The values are kept as printed.
- Chen Eq. 50 and 51 are fits of the exact first-mode optimum of an ideal beam with one damper; they are not building results. The exact Eq. 18, Taylor Eqs. 44-49, Lin's spectral analysis and Smith's two-regime damper are in [damped_outrigger_analysis.py.md](damped_outrigger_analysis.py.md).
- Malik and Smith results are for a 60-storey steel/RC building with a rigid outrigger; optimum ranges are not transferable to this 25-storey asymmetric RC building without a check.
- Saxena's damper properties are one ETABS case study; its printed 2022 USD rates (steel 650 and 850 per tonne; FVD 430, PFD 250, BRB 200 each) are in the register and used by `saxena2022_cost`. They are prices, not physical properties, and exclude foundation, labour and transport.


## L034 Xing, Gardoni, Zhou and Aguaguina 2021 (Eng. Struct. 245, 112868), read in full 2026-12-04
**Reading record.** The PDF has a garbled text layer (Type 3 fonts), so all 17 pages were read by OCR (300 dpi) and then every page 2-16 was inspected as a rendered image; equations and all of Tables 1-11 were checked against the image, not the OCR (the OCR misread xi_f = 0.742, t1 = 1.2 s, t2 = 9.0 s, T3 = 0.405 s, nu1 = 4.0e-3 and Eqs. 38, 40, 41, 42, 43). Pages 1 and 17 (title/abstract/introduction; reference list) were read from OCR text only. Figures 3, 6, 9 (single-parameter curves) and the fitted-surface colour plots of Figs. 12-15 were looked at but not digitised. The supplied files tagged L027 are this paper; the real L027 (Xing et al. 2023, JOBE, doi:10.1016/j.jobe.2023.107209) was not supplied and is NOT marked read.

**What the paper does.** A cantilever core (EI, uniform mass m, height H) carries one outrigger at a = x/H. Equivalent rotational stiffness and damping (Eqs. 7-12) go into a modal model (Eqs. 3-6), solved by the pseudo excitation method with complex modes (Eqs. 13-37) under a Clough-Penzien ground PSD (Eq. 14) or a Li wind-force PSD (Eq. 31). Response variances (Eq. 29) of top displacement, inter-story drift and core base moment are minimised over a for each system, and the optimum is fitted (Bayesian, MCMC) against one dimensionless parameter: Eq. 39 a = th1 w^th2 + th3 with w = w0 (OR1, Eq. 38), wd (OVD1, Eq. 40) or wB (OBRB1, Eq. 41); Tables 2-7 hold the posterior means, standard deviations and correlations. Optimal damper size is fitted as a quadratic surface of the damper variable and a (Eq. 42 for OVD1 with log10 gamma_cd, Eq. 43 for OBRB1 with gamma_Fy), Tables 8-11. Wind top-displacement OOLs are piecewise (breakpoints 0.278, 0.198, 0.291).

**What is registered.** 390 `xing2021.*` keys in `verified_source_values.py`, all source L034: Table 1 baseline (SI units converted once; Cd 8e9 N s/m = 8e6 kN s/m), ground and wind PSD parameters, nu1, nu2, breakpoints and annotated figure points, posterior mean and standard deviation of every theta and sigma in Tables 2-11, and three documented discrepancies. The correlation matrices (about 1,000 numbers) are not registered; they are in the paper's tables only.

**Applicability to the thesis (stated, not applied).** None of this changes the model. The fits come from one uniform cantilever core with a single rigid-plane outrigger, linear columns, no shear deformation, no soil-structure interaction, damper velocity exponent 1.0 and a BRB model; the thesis building is a 25-storey asymmetric RC core wall with nonlinear FVDs/BRBs. Eq. 39-43 are preliminary-design placement/size estimates and a comparison point for the M0-M6 outrigger levels, not a calibration or acceptance basis. Source purity: this is a separate source from L033 Chen (free vibration, ideal beam) and L056 Lin (spectral analysis); do not mix their damper parameters in one component.

**Paper-internal inconsistencies (recorded, nothing silently changed).**
- Eq. 39 with the printed Table 3 and Table 5 lower segments gives 0.365 (OR1, w0 = 0.278) and 0.352 (OVD1, wd = 0.198); Figs. 5a and 8a print 0.385 and 0.388. The OBRB1 lower segment (0.374) and all three upper segments (0.740, 0.797, 0.737 against computed 0.740, 0.793, 0.735) reproduce. The lower-segment posterior means have standard deviations up to 0.8 and correlation -1.000 between th1 and th3, so the three-decimal means cannot reproduce the curve exactly; use the figure annotation if the breakpoint value matters.
- Text of Sec. 4.1/4.2 says gamma is modelled as a function of (a, w0), but Eqs. 42-43 print w0 as the response; the code follows the equations. Eq. 42 uses log10(gamma_cd) and Eq. 43 uses gamma_Fy itself.
- Eq. 12 post-yield bracket (xy/xu + ln(xu/xy) - 1) is not the usual bilinear hysteretic form (1 - xy/xu) and goes to 0 at xu = xy, while the pre-yield branch is 2 zeta0 w, so Ceq drops discontinuously at yield. The source is ref. [30] (Xing, Zhou and Huang 2020, not supplied), so the form could not be checked there.
- Frequencies: w_g = 16.664 Hz, w_f = 0.26 Hz and Omega = 0.2 Hz are printed in Hz; Eq. 14 and the integration range (0-20 rad/s) are in rad/s; no conversion is stated. t1, t2 and c are printed with the soil parameters but do not appear in Eq. 14.
- Sec. 3 lists "(6) the BRB initial stiffness Fy": Fy is the yield force; kB is the initial stiffness (Table 1).
- Section heading 2.2 reads "(FEM)" for the pseudo excitation method; Eq. 28b prints no upper limit on the double sum.
- Table 1 values give w0 = 33.85 (SI), outside the fitted range 0-2: the fit applies when EIout is about 17 times the Table 1 value (consistent with Fig. 3a, where the OOL falls from 1 at base stiffness to about 0.6 at 1000 times).
- Table 7 (OBRB1 wind, top lower segment) has th2 = 1.129, the largest exponent; positive th2 also occurs for the wind drift fits (Table 3 0.331, Table 5 0.266, Table 7 0.317), the OVD1 wind base moment (Table 5, 0.009) and the earthquake fits for top and drift (0.47-0.78), while the earthquake base-moment fits for OR1 and OBRB1 have negative th2 (-0.149, -0.192) and th1 (-0.334, -0.234).
- Dimensions: keq (Eqs. 7, 9, 11a) is in m^2/s^2 and Eq. 10 and the post-yield Eq. 12 Ceq are in m^2/s (they carry r^2), but Eq. 8 and the elastic branch of Eq. 12 give Ceq in 1/s. Recorded as `xing2021.discrepancy.ceq_length_exponent_mismatch`; `xing2021_ceq_or1` and the elastic branch of `xing2021_obrb1` are returned as printed.


## L017 register consumers (2026-12-05)
`malik2023_optimal_ranges` returns the printed wind-plus-seismic optimum ranges (damped: eta 0.6-0.9, chi1 0.2-0.5, p 0.1-0.4; conventional: eta 0.65-1.0, p 0.1-0.4; Section 6 and conclusion 3, text layer of the supplied PDF) and `malik2023_check_parameters` compares a candidate (p from Eq. 1, chi1 from Eq. 4, eta) with them; `malik2023_series_delta` gives Kd/(Kd+Kc) (10/11 = 0.90909, printed 0.91). These are comparison tools for the paper's own 60-storey, single-outrigger prototype family; the seismic-only chi1 range (0.1-0.3) and wind-only ranges are not registered. `malik2023.inherent_damping` (2 percent) stays a documentation value. None of this feeds the project model (`tests/test_malik_kolay_2023_l017_consumer_20261205.py`).
