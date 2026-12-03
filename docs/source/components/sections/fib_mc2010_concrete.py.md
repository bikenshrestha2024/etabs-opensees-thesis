# fib_mc2010_concrete.py

[REF L066] fib Model Code 2010 final text, Sec. 5.1 (also L101 Bulletin 65, same values). Comparison-only; the building model keeps `concrete_grade`.

## Contents
- `table_5_1_8()`: Eci, Ec1, eps_c1, eps_c,lim and k for C12 to C120 (register `fib2010.t518.*`, printed values).
- `fctm` (Eq. 5.1-3a/3b), `eci_from_fck` / `eci_from_fcm` (Eq. 5.1-20/21 with Table 5.1-6 aggregate factors), `lightweight_modulus` (Eq. 5.1-22).
- `compression_stress`, `grade_stress_strain`: Eq. 5.1-26, sigma/fcm = (k eta - eta^2)/(1 + (k - 2) eta), defined up to eps_c,lim.
- `interpolate`: linear interpolation between grades (not a Model Code rule; used so `concrete_grade.mc2010_eps_c1` stays unchanged).

## Notes
- `concrete_grade.MC2010_EPS_C1_PER_MILLE` now derives from the register. C50 is 2.6 per mille in the final text (the March 2010 draft printed 2.5).
- Printed-table properties, not errors: eps_c1 is rounded to 0.1 per mille, so fcm/Ec1 differs from it by up to about 0.105 per mille (C12, C50, C60); Table 5.1-6 products are rounded (0.9 x 21500 = 19350, printed 19400).
- Not implemented: Eq. 5.1-27 (descending branch for design) and every chapter other than 5.1.
- Tests: `tests/test_literature_batch_peer_papers_20261203.py::TestFibMC2010`.
