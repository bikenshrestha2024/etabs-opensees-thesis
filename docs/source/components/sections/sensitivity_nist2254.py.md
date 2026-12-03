# sensitivity_nist2254.py

[REF L100] NIST TN 2254 (2023). Helpers for the thesis' parametric studies.

## Contents
`oat_cases` / `oat_responses` (+-20 percent or +-1 STD), `nominal_range_sensitivity` (Eq. 2), `normalized_local_sensitivity` (Eq. 4), `relative_deviation_ratio` (Eq. 5), `importance_index` (Eq. 6), `uniform_bounds` (mean +- sqrt(3) sigma), importance-factor points, `fosm_log` (Eq. 7 to 9).

## Notes
- No parameter ranges or COVs are supplied. The Haselton and Segura COV tables in the report are secondary there and are not registered.
- OAT and nominal range ignore interactions; FOSM is linear in log space.
- Tests: `TestNist2254`.
