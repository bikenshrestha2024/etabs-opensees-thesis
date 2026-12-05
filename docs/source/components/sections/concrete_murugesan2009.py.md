# concrete_murugesan2009.py

[REF L099] Murugesan Reddiar (2009), Texas A&M MSc thesis. Comparison-only.

## Contents
- Concrete: Eq. 90 to 96 (`eps_co`, `modulus`, `eps_cc`, `fcu`, `eps_sp`), three-branch curve Eq. 87 to 89 (`stress`) and closed-form inversion Eq. 97 to 99 (`strain_from_stress`).
- `unconfined_params`, `confined_params(fc, K)`; timber Eq. 132 to 135 as `timber_compression_params` / `timber_tension_params` (same relations, other symbols).
- `area_and_moment`, `stress_block`: exact piecewise integrals for alpha*beta and beta (alpha = alpha_beta/beta).
- `section_3_4_inputs`: the worked study inputs as printed; `timber_stress_block_nominal`: alpha 0.80, beta 0.67.

## Notes
- 2026-12-05: the printed closed forms (Eqs. 105-118; timber Eqs. 140-153 have the same form) are now coded in `stress_block_closed_form` and agree with the exact integrals to 1e-10 on every branch and with Tables 4-8 to the printed digits. The printed confined values are normalised by f'cc = K f'c; `stress_block` keeps its default `fc_ref = f'c` (pass `fc_ref = K f'c` to compare).
- Confined eps_f = eps_cu + 0.004 is from the appendix MATLAB code only. The Sec. 3.4 example uses eps_sp 0.007 and Ec 27000 MPa, not Eq. 95 and 92 (0.009, 27386 MPa at 30 MPa).
- `steel_stress_eq130` (Eqs. 130-131), `section_2_4_inputs` and `section_2_4_hand_row` reproduce the Sec. 2.4 hand computation: steel stresses, forces, P and M of Tables 3-8 to the printed digits.
- Documented discrepancies (register keys `murugesan2009.discrepancy.*`): the appendix stress-block listing omits K in the confined post-peak terms (Table 8 follows the printed equations); Tables 7-8 list cover alpha/beta at eps_sp while the forces use the actual strain; Eq. 100/103 print f'c while the closed forms and tables use K f'c for confined concrete.
- Section 1 (Eqs. 1-86) reviews other authors' models (Kent-Park, Popovics, Thorenfeldt, Tsai, Desayi, Scott, Mander, Yong, Bjerkeli, Li, stress-block proposals); read, nothing registered from it (secondary).
- Tests: `TestMurugesan`, `TestMurugesanFullRead` (tests/test_task5_l099_l100_l045_full_read.py).
