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
- The paper's trained Gaussian-process prediction models: Eqs. 10, 14 and 15 (rational quadratic kernel, posterior mean and covariance) are implemented as `rq_kernel` and `gpr_posterior`, and the fit statistics (2880 training points, R2 0.99, maximum residuals) are registered, but the MATLAB-trained hyper-parameters and the training data sit at the Appendix link, which was not reachable, so the four trained models are not reproduced. The response figures are not reproduced either.
- Table 5 is now registered (read from the rendered page 403): M6 at 15 percent and M7 at 30 percent, x0 and C for alpha 1.0 to 0.2, plus the Fig. 21 control maxima. Eq. 4 matches the alpha = 1.0 values within 2 percent and Eq. 5 the others within 6 percent (tests).
- Tests: `tests/test_fvd_maxwell_chalarca2022_20261203.py`.

## Performance: `maxwell_integrate` (2026-12-04)
**What changed.** The 80-iteration bisection no longer rebuilds a closure per sub-step. `h*kd` and `1/alpha` are computed once, the residual is inlined, and `v1 - v0` is computed once per interval. Every floating-point operation keeps its original order, so the output is bit-identical. The fixed 80 halvings are retained on purpose: an early exit on bracket collapse can differ in the last ulp.
**Evidence.** `test_integrator_matches_reference_bitwise` compares against the original closure form with `assertEqual` (no tolerance) for five (C, alpha, Kd, dt, substeps) cases, three initial forces and zero-velocity samples. One micro-benchmark (400 velocity samples, C=2, alpha=0.5, Kd=1e6, dt=0.01, 20 sub-steps, median of 7 runs, CPython 3.13.18 on x86_64): 0.0899 s before, 0.0704 s after, 1.28x.
**Scope and limits.** Operation-level only. This is a comparison-only module with no ETABS or building coupling, so it is not a solver or whole-analysis speed-up and not a native OpenSees damper measurement. Do not multiply this factor with any other timing. No tolerance, algorithm or output changed.
