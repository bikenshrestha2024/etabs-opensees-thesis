# rayleigh_damping_charney2008.py

[REF L045] Charney (2008), J. Struct. Eng. 134(4). Diagnostic algebra, no solver coupling.

## Contents
`rayleigh_coefficients` (Eq. 7), `damping_ratio` (Eq. 6), `damping_matrix` (Eq. 5), `modal_strain_energy_ratio` (Eq. 11), `frequencies_and_modes`, `approach_damping_ratios` (A: initial-stiffness C; B: a0, a1 from K0 with C updated; C: coefficients refitted at tangent frequencies) and `charney_example` (a0 0.183, a1 0.00128).

- Added 2026-12-05: `storey_stiffness_matrix`, `fig1_system` (original, Case 1 uniform 50 percent, Case 2 factors 0.9-0.1 from the top), `caughey_damping_ratio` (Eq. 3) and `caughey_coefficients` (Eq. 12 with b = -1, 0, 1; Eq. 13 with b = -1, 0).

## Notes
- Table 1 frequencies, the approach A ratio 1.414 (Case 1), the A lower-mode factor 2.5 and the B first-mode doubling (Case 2), the approach C coefficients and the Eq. 12/13 curve coefficients are reproduced (within the rounding of the printed frequencies).
- Documented discrepancies (`charney2008.discrepancy.*`): the Eq. 12 curve prints 0.00913 w where 0.000913 w gives 2 percent (factor-10 misprint); the local-stiffness section quotes a1 = 0.00183 against 0.00128; Fig. 1 labels the dashpots in kN-sec2/m and 111.4; Table 1 Case 1 mode 1 3.95 follows from the rounded 5.6.
- Thesis use (REFERENCE only, no damping change): see the 2026-12-05 evidence file engineering/agent_edits/20261205_L045_charney2008_full_read.md.
- Under uniform softening, B stays on the original damping curve and C restores the target ratios; A's ratio rises as frequency falls. Charney's results for yielding frames are not reproduced.
- Tests: `TestCharney2008`, `TestCharney2008FullRead`.

## Original source recheck (2026-12-05)

L045 pp. 583–586: Eq. 5 is C = a0 M + a1 K, Eq. 6 is the modal ratio, Eq. 7 fits coefficients, Eqs. 8–10 specify A/B/C, Eq. 11 is the modal-strain-energy approximation for nonclassical damping. Uniform 50% stiffness loss gives an A-to-original modal damping ratio of sqrt(2); C restores the original ratios in the uniform-loss example. Pp. 586–592 distinguish local plastic-hinge artificial viscous moments and possible negative tangent-based damping under P-Delta. These diagnostic functions assume positive modal frequencies; they do not certify stability, remove geometric stiffness, or configure the native solver. Do not infer that nominal 2% modal damping or the paper's specimen-specific coefficients are project defaults.
