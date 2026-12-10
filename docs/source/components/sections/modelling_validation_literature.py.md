# modelling_validation_literature.py — source documentation

**Python source:** [components/sections/modelling_validation_literature.py](../../../../components/sections/modelling_validation_literature.py)
**Values:** `components/sections/verified_source_values.py` (keys `sun2023.*`, `janevski2023.*`, `tsai2025.*`, `zapata2025.*`, `navarro2024.*`, `gremer2022.*`, `dedomenico2021.*`, `kiral2024.*`, `pant2016.*`, `mehmood2020.*`)
**Tests:** [tests/test_modelling_validation_literature_20261209.py](../../../../tests/test_modelling_validation_literature_20261209.py)

## What it does
Reference-only helpers for L150-L163 (14 papers, 2026-12-09). L150, L157, L158 and L159 were partly read; the other ten are abstract-level. Nothing here is an NBC 105:2025 value, a model default or an engineering acceptance. Verdict gate: SOURCE_CHECKED.

| Function | Paper |
|---|---|
| `rayleigh_coefficients`, `rayleigh_ratio`, `sun2023_target_within_asce_cap` | L150 Sun 2023 |
| `relative_error`, `janevski2023_*_error` | L151 Janevski 2023 |
| `alpha_in_range` | L158 De Domenico 2021, L159 Kiral 2024 |
| `pant2016_count_meets_minimum` | L160 Pant 2016 |
| `fvd_alpha_bracket`, `alpha_in_fvd_bracket` | L115 Altieri 2018 (thesis bracket 0.3 to 1.0) |
| `rayleigh_modal_difference`, `damping_survey`, `damping_basis_conflict` | L035, L150, L153 |
| `record_plan_status` | thesis recommendation (3-pair minimum, 7 to 11 recommended) |
| `baker2007_pulse_indicator`, `baker2007_pulse_class`, `baker2007_directivity_pulse`, `baker2007_expected_pulse_period_s` | L164 Baker 2007 Eqs. 3 and 5, the 0.85/0.15 thresholds, early-pulse and 30 cm/s criteria |

## Rules and caveats
- Sun et al. recommend a transient (tangent-stiffness) Rayleigh model with 0.025 at modes 1 and 9 for a RC wall-frame test building. This is evidence for the thesis Rayleigh review; it does not change the thesis damping setting. The repo's `apply_structural_rayleigh` already uses the committed-stiffness (betaKcomm) form, consistent with this recommendation (not run natively).
- Gremer et al. (steel frames) show that the second Rayleigh anchor mode choice changes vertical acceleration; not a value source.
- Damper exponent ranges differ between L158 (0.1 to 0.5, commercial) and L159 (0.3 to 2); recorded as DOCUMENTED_DISCREPANCY. The thesis FVD card keeps its own single source.
- Pant's seven-record result applies to isolated structures and is not an NBC 105:2025 record-count rule.
- Accelerations printed in m/s2 are stored in g.
- Baker 2007 helpers take the PGV ratio, energy ratio, t20/t10 times and PGV that the wavelet extraction would produce. The extraction (Daubechies order 4, ten coefficients) is not implemented here, because no wavelet library is installed and no record is available to validate it against. The method applies to fault-normal records of Mw above 5.5 within 30 km; it says nothing about Kathmandu-basin long-period content.

## l158_cd_update and l158_drift_cov (L158 De Domenico and Hajirasouliha 2021)

[REF L158 Eq. 16, doi:10.1007/s10518-021-01152-7]

`l158_cd_update(cd, drift_max, drift_target, gamma=None)` applies the paper's sequential rule `c_(n+1) = c_n (drift_max / drift_target)^gamma` to each damper level; `gamma` defaults to the registered 2.0, and values above 4.0 are flagged as not recommended. `l158_drift_cov(drifts)` is the convergence measure (population standard deviation over mean of the maximum drift ratios across levels; the paper does not state the divisor). Registered design values: alpha 0.3 (also inside the Altieri bracket used in this repository), drift targets 1.5 % (DBE) and 2.0 % (MCE), gamma 1.0 to 2.0 reasonable, 10 to 15 analyses to converge, u_tot 10.8 mm, market stroke up to 900 mm, added damping about 15 %.

Limits: 3-, 7- and 12-storey steel frames with an EC8 spectrum, interstorey dampers and no outrigger. Using the rule on the CO diagonals of the damped-outrigger building is a thesis choice that needs its own native NLTHA loop; nothing here sets a model default. `K = rho Cd` of the screening is the series damper-brace stiffness of this paper, with `u_tot` taken equal to the damper-axis amplitude (ratio 1, so the amplitude drops out for alpha = 1). Test: `tests/test_l158_fvd_design_procedure_20261210.py`.
