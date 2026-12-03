# fvd_maxwell_chalarca2022.py

[REF L004] Chalarca, Filiatrault, Perrone (2022), Structures 43, 388-406. Comparison-only module.

## Contents
Eq. 1 damper law, Eq. 2 Maxwell force rate (integrated by backward Euler because the ODE is stiff for large Kd), Eq. 3 series stiffness, Eq. 4 CL, Eq. 5 CNL (Gamma-function energy equivalence), Table 1 and 4 SDoF properties, Table 2 (x0 and C for 5 systems x 3 damping levels x 6 exponents), Table 3 braced periods, the four ground-motion intensities, the reported GPR errors.

## Units
Paper units are kN, mm, s: C in kN s^alpha/mm^alpha (register unit `kN/(mm/s)^a`, canonical), mass in kN s2/mm, x0 in mm (register canonical metres, read with `value(key, "mm")`), seismic weight in MN (canonical kN). To use C in a kN-m-s model call `verified_source_values.damping_coefficient(c, "kN/(mm/s)^a", "kN/(m/s)^a", alpha)`, which multiplies by 1000^alpha.

## Verified
- Eqs. 4 and 5 reproduce all 90 Table 2 values within 2.4 percent (worst case is the printed 1.3 against 1.27); Eq. 5 was read from the rendered page.
- 5 x 6 x 3 x 8 + 5 x 3 = 735 configurations, as printed.
- Table 3 equals 1/sqrt(1 + Kd/Kmod) to its printed decimals.

## Not reproduced
- The Gaussian-process prediction models (Sec. 4; distributed by the authors as a script) and the response figures.
- Table 5 (example systems M6, M7): its printed column layout was ambiguous, so it is not registered.
- Tests: `tests/test_fvd_maxwell_chalarca2022_20261203.py`.
