# concrete_chang_mander_1994.py

Concrete stress-strain basis of Chang and Mander (1994, NCEER-94-0006, L060), from which OpenSees Concrete07 and ConcreteCM descend. Comparison only; nothing is applied to the building model.

| Function | Report | Note |
|---|---|---|
| `initial_modulus`, `secant_modulus_045` | Eqs. 3-42, 3-43 | 8200 and 7200 f'c^0.375 MPa |
| `strain_at_peak`, `tsai_n`, `tsai_r`, `tsai_stress` | Eqs. 3-44 to 3-46 | Tsai form; r = f'c/5.2 - 1.9 (MPa) matches the psi form f'c/750 - 1.9 within 0.6 % |
| `tensile_strength` | Eqs. 3-84, 3-85 | 0.5 and 0.33 sqrt(f'c) |
| `softening_factor_model_b` | Eq. 3-89 | Vecchio-Collins Model B, adopted by the report |
| `mander_K_symmetric`, `balmer_K`, `richart_K`, `confined_peak_strain` | Eqs. 3-47, 3-73 to 3-81 | confinement strength and peak strain |

Data: register keys `chang_mander1994.*` (33). The report is a scan read by OCR (244 pages): values were taken only where OCR returned them clearly and an independent form agrees (psi versus MPa).
Not transcribed: the cyclic rules (Sec. 3.8-3.9), the dynamic strength factor Eq. 3-90 (OCR illegible), the steel model and fatigue chapters (2), the CIST shear model and fiber-element chapters (4).
Mander, Priestley and Park (1988, L032) register keys `mander1988b.*` (26) hold the observed-behaviour statistics (ke ranges, model-to-test ratios 1.017 / 0.987 / 1.095, hoop-fracture strains); per-specimen tables are not transcribed.
Tests: `tests/test_wall_and_concrete_literature_20261203.py`.
