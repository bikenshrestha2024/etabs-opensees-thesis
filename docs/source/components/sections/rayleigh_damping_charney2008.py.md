# rayleigh_damping_charney2008.py

[REF L045] Charney (2008), J. Struct. Eng. 134(4). Diagnostic algebra, no solver coupling.

## Contents
`rayleigh_coefficients` (Eq. 7), `damping_ratio` (Eq. 5), `damping_matrix`, `modal_strain_energy_ratio` (Eq. 11), `frequencies_and_modes`, `approach_damping_ratios` (A: initial-stiffness C; B: a0, a1 from K0 with C updated; C: coefficients refitted at tangent frequencies) and `charney_example` (a0 0.183, a1 0.00128).

## Notes
- Under uniform softening, B stays on the original damping curve and C restores the target ratios; A's ratio rises as frequency falls. Charney's results for yielding frames are not reproduced.
- Tests: `TestCharney2008`.
