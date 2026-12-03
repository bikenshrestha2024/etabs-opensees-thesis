# damped_outrigger_literature.py — source documentation

**Python source:** [components/sections/damped_outrigger_literature.py](../../../../components/sections/damped_outrigger_literature.py)
**Values:** `components/sections/verified_source_values.py` (blocks `chen2010`, `smith2007`, `malik2023`, `lin2018`, `saxena2022`, `korkmaz2026`, `guerrero2025`)
**Tests:** [tests/test_damped_outrigger_literature_20261203.py](../../../../tests/test_damped_outrigger_literature_20261203.py)

## What it does
Closed-form relations and printed numbers from seven papers, read in full on 2026-12-03, callable from any module. [REF L033 Chen 2010 Eqs. 11, 50, 51] [REF L017 Malik and Kolay 2023 Eqs. 1, 3-5] [REF L056 Lin 2018 Eqs. 3, 14-19] [REF L010 Korkmaz 2026 Eq. 5, 6, Table 4, Table 5] [REF L012 Guerrero 2025 Eqs. 5-16, Tables 2, 5] [REF L001 Smith and Willford 2007] [REF L058 Saxena 2022 Eqs. 3-4]

| Paper | Functions |
|---|---|
| L033 Chen | `chen2010_xi_max`, `chen2010_c_opt`, `chen2010_damper_coefficient` |
| L017 Malik | `malik2023_p`, `_chi1`, `_maxwell_equivalent`, `_beta_alpha`, `_energy_equivalent_C` |
| L056 Lin | `lin2018_kb`, `_kg`, `_Sbc`, `_R`, `_yield_rotation`, `_ud_y_from_theta`, `_equivalent`, `_Dh`, `_Rdb_target`, `_column_design_force` |
| L010 Korkmaz | `korkmaz2026_fvd_force`, `_lambda`, `_xi_eq`, `_supplemental`, `_xi_linear_braced`, `_xi_nonlinear_braced` |
| L012 Guerrero | `guerrero2025_cumulative_ductility`, `_adjustment_factor_bounds`, `_Ptu_Pcu`, `_fatigue_capacity` (M1-M4), `_miner_damage` |
| L001 Smith | `smith2007_force`, `smith2007_failure_check` |
| L058 Saxena | `saxena2022_outrigger_heights`, `saxena2022_factors` |

## Rules
- One paper per component: do not take Chen's optimum with Malik's ranges inside the same damper. The source ledger (`source_purity.py`) is unchanged by this module.
- Units m, kN, s, MPa. Table 4 damping coefficients are printed in kN (s/m)^a and stored as printed (unit `1`); convert with `damping_coefficient`.
- Nothing here edits a model. These are checks and design-range references.

## What was checked
Limiting cases (alpha = 1 gives beta = 1 and lambda = pi; Maxwell limits; Lin Eq. 15 identity and Eq. 16 round trip; Guerrero M1 solves its own equation; Saxena Appendix B row M_PFD gives 1.30, 0.33, 0.34 as printed). Korkmaz Figure 7 values (E_D 10.0499, E_S 2.4441) reproduce the printed 32.72 %.

## Limits and paper-internal inconsistencies
- Smith quotes alpha 0.4-2.0; other sources in the repo use 0.1-2 (Chen's fit domain, device catalogues): both stay documented, neither overrides the other.
- Lin Section 2.5: printed Ny 12368 kN does not equal kd x ud_y (12636 kN) nor 345 MPa x 48576 mm2 (16759 kN). The values are kept as printed.
- Chen Eq. 50 and 51 are fits of the exact first-mode optimum of an ideal beam with one damper; they are not building results. The exact characteristic equation (Eq. 18) and the Taylor approximation (Eqs. 44-49) are NOT implemented here.
- Lin's spectral analysis (iteration of Eqs. 18-20 with a design spectrum and SRSS over four modes) is not implemented; only its building blocks are.
- Malik and Smith results are for a 60-storey steel/RC building with a rigid outrigger; optimum ranges are not transferable to this 25-storey asymmetric RC building without a check.
- Saxena's damper properties are one ETABS case study (linear-link FVD, PFD, BRB, viscoelastic) and its cost rates are Indian/Chinese 2022 market numbers; only the cost and factor definitions are coded.
