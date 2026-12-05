# rayleigh_damping_charney2008.py

[REF L045] Charney (2008), J. Struct. Eng. 134(4). Diagnostic algebra, no solver coupling.

## Contents
`rayleigh_coefficients` (Eq. 7), `damping_ratio` (Eq. 6), `damping_matrix` (Eq. 5), `modal_strain_energy_ratio` (Eq. 11), `frequencies_and_modes`, `approach_damping_ratios` (A: initial-stiffness C; B: a0, a1 from K0 with C updated; C: coefficients refitted at tangent frequencies) and `charney_example` (a0 0.183, a1 0.00128).

## Notes
- Under uniform softening, B stays on the original damping curve and C restores the target ratios; A's ratio rises as frequency falls. Charney's results for yielding frames are not reproduced.
- Tests: `TestCharney2008`.

## Original source recheck (2026-12-05)

L045 pp. 583–586: Eq. 5 is C = a0 M + a1 K, Eq. 6 is the modal ratio, Eq. 7 fits coefficients, Eqs. 8–10 specify A/B/C, Eq. 11 is the modal-strain-energy approximation for nonclassical damping. Uniform 50% stiffness loss gives an A-to-original modal damping ratio of sqrt(2); C restores the original ratios in the uniform-loss example. Pp. 586–592 distinguish local plastic-hinge artificial viscous moments and possible negative tangent-based damping under P-Delta. These diagnostic functions assume positive modal frequencies; they do not certify stability, remove geometric stiffness, or configure the native solver. Do not infer that nominal 2% modal damping or the paper's specimen-specific coefficients are project defaults.
