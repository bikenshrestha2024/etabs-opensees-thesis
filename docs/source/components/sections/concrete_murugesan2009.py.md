# concrete_murugesan2009.py

[REF L099] Murugesan Reddiar (2009), Texas A&M MSc thesis. Comparison-only.

## Contents
- Concrete: Eq. 90 to 96 (`eps_co`, `modulus`, `eps_cc`, `fcu`, `eps_sp`), three-branch curve Eq. 87 to 89 (`stress`) and closed-form inversion Eq. 97 to 99 (`strain_from_stress`).
- `unconfined_params`, `confined_params(fc, K)`; timber Eq. 132 to 135 as `timber_compression_params` / `timber_tension_params` (same relations, other symbols).
- `area_and_moment`, `stress_block`: exact piecewise integrals for alpha*beta and beta (alpha = alpha_beta/beta).
- `section_3_4_inputs`: the worked study inputs as printed; `timber_stress_block_nominal`: alpha 0.80, beta 0.67.

## Notes
- The thesis prints closed-form stress-block expressions (Sec. 2.3); they were NOT compared. The integrals here were derived again and agree with numerical quadrature to about 1e-11.
- Confined eps_f = eps_cu + 0.004 is from the appendix MATLAB code only. The Sec. 3.4 example uses eps_sp 0.007 and Ec 27000 MPa, not Eq. 95 and 92 (0.009, 27386 MPa at 30 MPa).
- Tests: `TestMurugesan`.
