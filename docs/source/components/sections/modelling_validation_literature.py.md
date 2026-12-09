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
