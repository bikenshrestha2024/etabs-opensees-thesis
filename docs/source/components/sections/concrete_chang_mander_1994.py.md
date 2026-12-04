# concrete_chang_mander_1994.py

Concrete stress-strain basis of Chang and Mander (1994, NCEER-94-0006, L060), from which OpenSees Concrete07 and ConcreteCM descend. Comparison only; nothing is applied to the building model.

| Function | Report | Note |
|---|---|---|
| `initial_modulus`, `secant_modulus_045` | Eqs. 3-42, 3-43 | 8200 and 7200 f'c^0.375 MPa |
| `strain_at_peak`, `tsai_n`, `tsai_r`, `tsai_stress` | Eqs. 3-44, 3-45, 3-17, 3-128 | Tsai form; r = f'c/5.2 - 1.9 (MPa) matches the psi form f'c/750 - 1.9 within 0.6 % |
| `tensile_strength` | Eqs. 3-84, 3-85 | 0.5 and 0.33 sqrt(f'c) |
| `softening_factor_model_b` | Eq. 3-89 | Vecchio-Collins Model B, adopted by the report |
| `mander_K_symmetric`, `balmer_K`, `richart_K`, `confined_peak_strain` | Eqs. 3-47, 3-73 to 3-81 | confinement strength and peak strain |
| `dynamic_strength_factor` | Eq. 3-90 | Df = (1 + (rate/(0.035 f'c^2))^(1/6)) / (1 + (1e-5/(0.035 f'c^2))^(1/6)), f'c in MPa; equals 1 at 1e-5 per s (read from the rendered page) |
| `compression_unloading`, `tension_unloading` | Eqs. 3-150 to 3-167 | unloading regression (Esec, Epl, df, de, plastic strain, new point, return strain); tested for internal consistency only |
| `transition_curve_stress` | Eqs. 3-145 to 3-149 | smooth connecting curve through start/end points and slopes |

Data: register keys `chang_mander1994.*` (33). The report is a scan read by OCR (244 pages): values were taken only where OCR returned them clearly and an independent form agrees (psi versus MPa).
Added: steel damage and strain rate (`steel_damage_chang_mander_1994.py`, doc page of the same name) and shear / CIST relations (`shear_cist_chang_mander_1994.py`, doc page of the same name). Register keys `chang_mander1994.*` now 78.
Cyclic Rules 1-15 (Sec. 3.9) are in `concrete_cyclic_rules_chang_mander_1994.py`; the steel Menegotto-Pinto and cyclic rules (Eqs. 2-7 to 2-85) are in `steel_cyclic_chang_mander_1994.py`. Not reproduced: Rules 1, 2, 5, 6 as separate functions (they are the monotonic envelope and the elastic branches, covered by `compression_envelope`/`tension_envelope`), and the Sec. 3.10 comparison figures.
Mander, Priestley and Park (1988, L032): register keys `mander1988b.*` (see `mander1988_observed_behavior.py.md`) plus the per-specimen tables in `LITERATURE/Components/mander1988b_circular_columns.csv` (17 rows) and `mander1988b_rectangular_walls.csv` (16 rows, results blank for the plain walls 7, 8, 15, 16), loaded by `mander1988_observed_behavior.py`. The mean ratios of the transcribed columns reproduce the printed 1.017 / 0.987 / 1.095, and f'cc from ke, rho_s and fyh through `mander_K_symmetric` reproduces the printed theoretical f'cc within 1 %.
Tests: `tests/test_wall_and_concrete_literature_20261203.py`, `tests/test_chang_mander_shegay_mander_full_20261203.py`.

Correction (2026-12-03): `tsai_n` and `tsai_stress` previously used a Popovics-like form with n = Ec/(Ec - f'c/eps_c) cited to Eq. 3-46, which are the Richart confinement equations; the stress overshot f'c before the peak. They now implement Eq. 3-17 with n = Ec eps_c/f'c (Eq. 3-128), verified on the rendered pages; a regression test checks the curve never exceeds f'c and has zero slope at the peak.

Complete-read additions (2026-12-04, L060 re-read; comparison only, no production change): `saenz_stress`, `popovics_stress`, `tulin_gerstle_stress`, `kabaila_stress`, `mirza_hsu_stress` (Eqs. 3-6, 3-8, 3-10, 3-12, 3-13); `ec_review_mpa`, `klink_unit_weight_pcf`, `eps_peak_review` (Eqs. 3-18 to 3-35, 3-41); `confined_circular_effectiveness`, `confined_rect_effectiveness`, `surface_A`, `surface_B`, `confined_strength_ratio_approx`, `k1_from_ratio`, `confined_descending_drop` (Eqs. 3-59 to 3-70, 3-74, 3-76, 3-82); `softening_model_1986`, `softening_mikame`, `tension_vecchio_collins` (Eqs. 3-86, 3-89b, 3-89e); `partial_unloading_shift`, `partial_reloading_unloading_point` (Eqs. 3-91 to 3-103; the general Eqs. 3-104 to 3-108 are not implemented); `unconfined_energy_capacity`, `hoop_fracture_energy_density`, `first_hoop_fracture_strain` (Eqs. 3-203 to 3-208). Register keys `chang_mander1994.*` now 296, including Aycardi Tables 4-1/4-2 (`aycardi.*`) and five `discrepancy.*` keys: the printed MPa form of eps'c (/28) and of the Saenz eps'c are inconsistent with the psi forms (psi forms used), Eq. 3-10 is Popovics n = 3 not Saenz, Eq. 3-204 prints the wrong integrand, and Eq. 3-46 is numbered twice. Test: `tests/test_l060_complete_read_20261204.py`.
