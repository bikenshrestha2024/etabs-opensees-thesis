# layered_shell_wall_stokley_lowes_2024.py

[REF L009] Stokley and Lowes (2024), PEER Report 2024/11, DOI 10.55461/AMQF4907. Layered DKGQ shell calibration for planar flexure-controlled RC walls (OpenSees 3.3.0).

## Contents
- `unconfined_crushing_energy_n_per_mm` (Eq. 3.9b), `confined_crushing_energy_n_per_mm` (Eq. 3.12, rev 2.64 from Table 5.2).
- `cracked_shear_modulus_mpa` (Eqs. 3.13, 3.14; stc 0.056, v 0.2), `cyclic_rupture_strain` (Eq. 3.16; srs 0.29).
- `mesh_aspect_ok` (Sec. 3.5.1.1: DKGQ h/l 1 to 3, MITC4 h/l 1 to 2), `steel02_R0_in_recommended_band` (R0 10 to 20).
- Values live in `verified_source_values` under `stokley_lowes2024.*`, provenance PUBLISHED_CALIBRATED.

## Recorded discrepancies (not reconciled)
- rev: 2.64 (Table 5.2, Sec. 5.4 simulations) vs 2.56 (Sec. 6.1.1); both registered.
- Shear-retention COV: 69 percent (Table 5.1) vs 67 percent (text); not registered.
- Eq. 3.9a (0.0134 f'c k/in, psi) is about 170 times Eq. 3.9b when read literally; SI form used.

## Applicability
Planar walls, quasi-static tests. Thesis walls with openings and NLTHA loading: APPLICABLE_WITH_LIMITATIONS; the module does not change any production model and is not native ETABS-OpenSees acceptance. Eq. 3.8 (residual strain) not implemented (printed form unreadable). Report accuracy: strength error 8.0 percent (calibration) and 5.0 percent (validation); failure mode correct 60 and 65 percent.

Tests: `tests/test_stokley_lowes_2024_layered_shell_20261204.py`.
