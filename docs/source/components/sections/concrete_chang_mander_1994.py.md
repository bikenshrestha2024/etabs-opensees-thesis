# concrete_chang_mander_1994.py

Concrete stress-strain basis of Chang and Mander (1994, NCEER-94-0006, L060), from which OpenSees Concrete07 and ConcreteCM descend. Comparison only; nothing is applied to the building model.

| Function | Report | Note |
|---|---|---|
| `initial_modulus`, `secant_modulus_045` | Eqs. 3-42, 3-43 | 8200 and 7200 f'c^0.375 MPa |
| `strain_at_peak`, `tsai_n`, `tsai_r`, `tsai_stress` | Eqs. 3-44 to 3-46 | Tsai form; r = f'c/5.2 - 1.9 (MPa) matches the psi form f'c/750 - 1.9 within 0.6 % |
| `tensile_strength` | Eqs. 3-84, 3-85 | 0.5 and 0.33 sqrt(f'c) |
| `softening_factor_model_b` | Eq. 3-89 | Vecchio-Collins Model B, adopted by the report |
| `mander_K_symmetric`, `balmer_K`, `richart_K`, `confined_peak_strain` | Eqs. 3-47, 3-73 to 3-81 | confinement strength and peak strain |
| `dynamic_strength_factor` | Eq. 3-90 | Df = (1 + (rate/(0.035 f'c^2))^(1/6)) / (1 + (1e-5/(0.035 f'c^2))^(1/6)), f'c in MPa; equals 1 at 1e-5 per s (read from the rendered page) |
| `compression_unloading`, `tension_unloading` | Eqs. 3-150 to 3-167 | unloading regression (Esec, Epl, df, de, plastic strain, new point, return strain); tested for internal consistency only |
| `transition_curve_stress` | Eqs. 3-145 to 3-149 | smooth connecting curve through start/end points and slopes |

Data: register keys `chang_mander1994.*` (33). The report is a scan read by OCR (244 pages): values were taken only where OCR returned them clearly and an independent form agrees (psi versus MPa).
Added: steel damage and strain rate (`steel_damage_chang_mander_1994.py`, doc page of the same name) and shear / CIST relations (`shear_cist_chang_mander_1994.py`, doc page of the same name). Register keys `chang_mander1994.*` now 78.
Not transcribed or not implemented: the Menegotto-Pinto parameter rules and the ten cyclic steel rules (Ch. 2, Eqs. 2-7 to 2-85), the concrete rule-by-rule state machine (Rules 1 to 15, Sec. 3.9.4 to 3.9.6 and Eqs. 3-170 onward), the Park-Paulay cracked shear stiffness (Eqs. 4-118, 4-120), the zone lengths of Eq. 4-122, the moment-curvature and column-procedure steps of Ch. 4, and the validation figures. The report is a scan; equations were read from rendered pages where OCR was unclear, and only the ones listed above are implemented.
Mander, Priestley and Park (1988, L032): register keys `mander1988b.*` (26) plus the per-specimen tables in `LITERATURE/Components/mander1988b_circular_columns.csv` (17 rows) and `mander1988b_rectangular_walls.csv` (16 rows, results blank for walls 7, 8, 15, 16), loaded by `mander1988_observed_behavior.py`. The mean ratios of the transcribed columns reproduce the printed 1.017 / 0.987 / 1.095, and f'cc from ke, rho_s and fyh through `mander_K_symmetric` reproduces the printed theoretical f'cc within 1 %.
Tests: `tests/test_wall_and_concrete_literature_20261203.py`, `tests/test_chang_mander_shegay_mander_full_20261203.py`.
