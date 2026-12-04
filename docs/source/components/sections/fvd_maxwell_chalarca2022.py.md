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

## Complete re-read (2026-12-04)
All 19 pages, Eqs. 1-15, Tables 1-5 and the Fig. 11/18/21 statements were re-read (text plus rendered pages 3, 13, 14).
- **Eq. 3 corrected.** The printed form is 1/Kd = 2/Kconnection + 1/Kbrace + 1/Kdamper (Fig. 2: a connection at each end, one brace). The earlier code used 1/Kconnection + 2/Kbrace; the old test used equal stiffnesses and could not detect it. No consumer outside the test called it.
- **Eqs. 6-7.** `dynamic_amplification_factor` (classical control-system DAF; 25 at resonance for 2 percent, as printed in the Fig. 18 caption) and `maxwell_linear_dynamic_amplification` (alpha = 1 Maxwell damper, derived from Eq. 2 in the frequency domain; checks: Kd -> inf gives total damping 0.02 + xi, Kd -> 0 gives the control system 25, locked-damper resonance equals the Table 3 braced period). Alpha < 1 has no closed form and is not covered.
- **Registered additionally:** ground-motion set sizes (P-695 22 pairs / 44 records, FEMA-355F 10 pairs / 20 records, M 6.0-7.3, scaling period 1.0 s), example Kd/Kmod 1.2 and 2.5 (pairing M6/M7 by order of listing), frequency-response amplitude 0.1 g, control peak DAF 25, Fig. 11 extreme peak period 0.41 s, the conclusion thresholds (1.5x acceleration, xi > 20 percent, alpha < 0.5) and the MPRD Kd/Kmod thresholds of Sec. 3.1.
- **Documented paper-internal points:** Table 1 omega and mass are rounded (M2: m w^2 = 201.6 against Kmod = 200); Sec. 3.4.2 refers to Fig. 10 for the MPFAA trends (the MPFAA figures are Figs. 12-13); Fig. 18 axes are cut at 20 while the caption gives 25; for alpha = 1 the displacement resonance does not move to shorter periods (the shortening of Sec. 3.4.3 belongs to low alpha), so no such claim is tested for the linear damper.
- **Applicability:** comparison and sensitivity only (SDoF, FEMA P-695, Kmod 200 kN/mm). Nothing here changes a building-model damper or a default; the thesis FVD parameters stay governed by their own source.
