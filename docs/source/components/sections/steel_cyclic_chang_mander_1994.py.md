# steel_cyclic_chang_mander_1994.py

[REF L060] Chang and Mander (1994), NCEER-94-0006, Chapter 2: cyclic reinforcing-steel model. Comparison-only; it is not wired into any ETABS/OpenSees run and does not change a model value.

## Contents

| Group | Functions | Equations |
|---|---|---|
| Envelopes | `hardening_exponent`, `monotonic_stress`, `envelope_stress`, `envelope_tangent` | 2-45, 2-46 |
| Menegotto-Pinto | `mp_stress`, `mp_tangent`, `mp_parameters`, `limiting_case_stress` | 2-7, 2-15 to 2-24, 2-42 to 2-44 |
| Reversal parameters | `initial_modulus_unloading/loading`, `r_unloading/loading`, `k_rev` | 2-63 to 2-66 |
| Shifted origins and targets | `shifted_origin_compression/tension`, `plateau_reversal_*`, `returning_strain_increment`, `modified_start_strain` | 2-47 to 2-62, 2-71 to 2-78 |
| Degradation | `degradation_m`, `degradation_k`, `update_scale` | 2-81 to 2-85 |

## Notes

- `mp_parameters` solves the curve parameter `a` by bisection instead of the printed Newton step; the result is checked in the tests to start at (eps0, f0) with slope E0 and to reach (eps_f, f_f) with slope Ef. R is capped at the register value (about 25) unless Rmin requires more.
- All coefficients come from register keys `chang_mander1994.steel.{mp,env,rev,deg}.*` through `verified_source_values.value`.
- Not reproduced: the full ten-rule hysteresis driver (rule selection and history bookkeeping) as one stateful class; only the formulas each rule uses are provided. Eq. 2-111 (fy unit) is unconfirmed and lives with the fatigue code, not here.
- Tests: `tests/test_chang_mander_shegay_mander_full_20261203.py` (ChangManderSteelCyclic, SteelRCap).
