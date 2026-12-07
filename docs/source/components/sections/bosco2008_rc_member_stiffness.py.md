# bosco2008_rc_member_stiffness.py

**Python source:** [components/sections/bosco2008_rc_member_stiffness.py](../../../../components/sections/bosco2008_rc_member_stiffness.py)
**Tests:** [tests/test_l071_bosco_ghersi_leanza_2008_20261205.py](../../../../tests/test_l071_bosco_ghersi_leanza_2008_20261205.py)

[REF L071] Bosco, Ghersi and Leanza, *Force-displacement relationships for R/C members in seismic design*, 14th WCEE, Beijing 2008, paper 14_08-02-0067 (no DOI). Read in full 2026-12-05 (all 8 pages; pp. 3 and 6 viewed as images). Ledger: `engineering/agent_edits/20261205_L071_bosco_ghersi_leanza_2008.md`.

## Contents
- `confined_ultimate_strain` (eq. 3.1, eps_shu = 0.10 default) passes the L071 intercept and coefficient from the register to `mander_confinement.ultimate_strain_energy_balance`.
- `strain_penetration_length` (L_SP = 0.022 fy db), `plastic_hinge_width` (eq. 5.1, L_P = 0.05 l + L_SP), `tension_shift` (0.5 z cot theta).
- `beam_moment_rotation` (eq. 6.1), `column_drift` (eq. 7.1), `conventional_beam_stiffness` (6 Ec Ig / L), `conventional_column_stiffness` (12 Ec Ig / h^3).
- Register keys `bosco2008.*`: the constants above, the Sec. 1 quotations of EC8 and FEMA 356 cracked-stiffness fractions, the eps limits (0.0035 unconfined, 0.04 longitudinal bars, 0.10 hoops) and the three worked examples.

## Applicability and consumers
Eq. 3.1 applies to the confined core strain capacity and is the k = 1.4 form already offered by `column_confinement_option` (register checks: MATCH for 1.4 and for 0.10 as the high hoop-strain sensitivity). The member examples are Italian C20/25 / B450C beams and columns with mean strengths; the K/Kg about 0.20 and the F/FRd = 0.4 drop are example results, not stiffness modifiers for NBC 105:2025. L_SP uses the same 0.022 as L073 (`wall_deformation_capacity.nz_lsp`; tested equal); this module reads its own key so the two papers are not mixed.

## Documented discrepancy
The plastic-hinge source is cited 'Barnard and Johnson, 1965' in the text and listed as 'Bernard, P.R.' in the references (register key `bosco2008.discrepancy.barnard_bernard`). Not implemented: the fibre M-chi solver and the cantilever F-delta integration (procedural, no further constants).
