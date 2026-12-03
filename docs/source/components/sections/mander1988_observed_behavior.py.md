# mander1988_observed_behavior.py

Loader for the per-specimen tables of Mander, Priestley and Park (1988b, L032) and their reported statistics. Comparison only.

`load_circular_columns` (17 rows; the two plain cylinders have no ratios), `load_rectangular_walls` (16 rows; results are blank for walls 7, 8, 15, 16 in the transcription), `mean_ratios`, `reported_circular_means`, `ke_in_reported_range`. Tests check that the mean ratios equal the printed 1.017 / 0.987 / 1.095, that f'cc follows from ke, rho_s, fyh through the symmetric-triaxial K, and that fl = ke rho fyh for the walls within 1.5 %.
Tests: `tests/test_chang_mander_shegay_mander_full_20261203.py`.
