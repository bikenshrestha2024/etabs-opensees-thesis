# steel_damage_chang_mander_1994.py

Reinforcing-steel low-cycle fatigue damage, incipient-fracture factor and strain-rate relations of Chang and Mander (1994, NCEER-94-0006, L060, Sec. 2.6 to 2.8), read from rendered pages of the scan. Comparison only; nothing is applied to the building model.

| Function | Equations | Note |
|---|---|---|
| `cycles_to_failure`, `miner_cycle_damage`, `equivalent_amplitude_miner` | 2-88, 2-89, 2-92, 2-93 | Manson-Coffin and Palmgren-Miner, c = -0.5 |
| `strain_history_mean_std`, `equivalent_amplitude_strain_domain`, `equivalent_amplitude_time_domain` | 2-94 to 2-100 | sqrt(3) and sqrt(2) factors; a triangular history gives eps_ae equal to its amplitude (tested) |
| `damage_A`, `damage_B`, `energy_capacity`, `energy_damage_increment`, `panthaki_AB` | 2-101 to 2-105 | energy damage index; printed A, B (1.22 ksi, -1.06 bars; 1.09 ksi, -1.4 prestressing) and the empirical A, B equations are different fits and are not equal |
| `fracture_factor`, `fracture_u`, `mean_damage`, `damage_scatter`, `fracture_stress_factor` | 2-106 to 2-110 | Fr with R = 3.27, sigma 0.2 single bar, 0.4 several |
| `yield_strength_rate_ratio`, `strain_rate_ds` | 2-111, 2-112 | the unit of fy in Eq. 2-111 was not confirmed on the page (psi assumed; the fy terms change the ratio by under 3 %) |

Data: register keys `chang_mander1994.steel.*`. The Menegotto-Pinto parameter solver and the ten cyclic rules (Eqs. 2-7 to 2-85) are in `steel_cyclic_chang_mander_1994.py`.
Tests: `tests/test_chang_mander_shegay_mander_full_20261203.py`.
