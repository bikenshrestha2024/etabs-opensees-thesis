# sensitivity_nist2254.py

[REF L100] NIST TN 2254 (2023). Helpers for the thesis' parametric studies.

## Contents
`oat_cases` / `oat_responses` (+-20 percent or +-1 STD), `nominal_range_sensitivity` (Eq. 2), `normalized_local_sensitivity` (Eq. 4), `relative_deviation_ratio` (Eq. 5), `importance_index` (Eq. 6), `uniform_bounds` (mean +- sqrt(3) sigma), importance-factor points, `fosm_log` (Eq. 7 to 9).

- Added 2026-12-05: `swing_weight` (Eq. 1), `dlor` (Eq. 3), `second_importance_factor` / `third_importance_factor`, `oat_run_count` (2N + 1), `pearson_r` (Eq. 13), `io_correlation` (Eq. 22), `spearman_rho`, `partial_correlation` (Eq. 14), `smirnov_statistic` (Eq. 16), `cramer_von_mises_statistic` (Eq. 17), `mann_whitney_rank_sum` (Eq. 18), `squared_ranks_statistic` (Eq. 19), `mutual_information_index` (Eqs. 10-12), `tornado_swings` (Algorithm 1 lines 7, 8).

## Notes
- The sqrt(3) key was re-located: the print (Sec. 3.10) says Haselton et al. used mu +- sqrt(3) sigma; "uniform" is an interpretation, not printed.
- Documented discrepancies (`nist2254.discrepancy.*`): garbled Eq. 13 denominator, the "Sentime-consuming (SC)" label, Algorithm 1 line 7 equals 2 (not 1) for an insensitive input, Eq. 17 summation points not stated (pooled values used), Eq. 19 pooling of the U ranks not stated (pooled ranks used); both MODEL_ASSUMPTION_NOT_IN_SOURCE. Keys whose value is an equation or line number say so in their meaning.
- No parameter ranges or COVs are supplied. The Haselton and Segura COV tables in the report are secondary there and are not registered.
- OAT and nominal range ignore interactions; FOSM is linear in log space.
- Tests: `TestNist2254`, `TestNist2254FullRead`.
