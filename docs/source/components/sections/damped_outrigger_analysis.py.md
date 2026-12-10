# damped_outrigger_analysis.py — source documentation

**Python source:** [components/sections/damped_outrigger_analysis.py](../../../../components/sections/damped_outrigger_analysis.py)
**Tests:** [tests/test_damped_outrigger_analysis_20261203.py](../../../../tests/test_damped_outrigger_analysis_20261203.py)
**Companion:** [damped_outrigger_literature.py.md](damped_outrigger_literature.py.md) (closed-form relations and printed values)

## What it does
Solvers for the parts of the read papers that need iteration or a modal solve. [REF L033 Chen 2010 Eqs. 18-19, 43-51] [REF L056 Lin 2018 Eqs. 4-13, 16-21, Tables 4 and 6] [REF L001 Smith and Willford 2007 Sections 4.3, 5.9, 6]

| Paper | Function | Check |
|---|---|---|
| L033 | `chen2010_f`, `chen2010_mode` (exact Eq. 18 with continuation in c, then Eq. 19) | c = 0 gives Table 1 (1.875, 4.694, 7.855, 10.996, 14.137); series equals Eq. 43 |
| L033 | `chen2010_optimum_exact` | xi_max within 0.01 of the Eq. 50 fit, c_opt within 12 % of Eq. 51 (flat optimum) |
| L033 | `chen2010_taylor_first_mode` (Eqs. 44-49) | equals the root of the truncated cubic exactly; 1-6 % from the exact root |
| L056 | `lin2018_um_modes` (UM model, rotational spring kg at alpha h) | example periods 2.485/0.507/0.198/0.0999 s against printed 2.498/0.512/0.198/0.100 (0.5/0.9/0.1/0.1 %); effective mass ratios, normalised over four modes, 72.8/16.4/7.2/3.7 % against printed 72.6/16.5/7.2/3.7 |
| L056 | `lin2018_yield_roof_displacements`, `_post_yield_periods`, `_spectral_analysis`, `_reduction_factors` | mode-1 yield drift 0.133 % exact; mode 2 0.049 % against 0.052 %; SRSS arithmetic of Table 6 |
| L116 | `tan2014_f`, `tan2014_mode`, `tan2014_optimum` (Eq. 29, damper in series with perimeter columns; c = Cd r^2/(L sqrt(m EI)), p = EI/(2 Ec Ac r^2)) | c = 0 gives 1.8751; first-mode optimum at position 0.51 reproduces printed Table 2: c 0.47/0.23/0.16/0.10/0.06 (computed 0.4705/0.2312/0.1609/0.1013/0.0585, within one printed step) and zeta 0.93/0.27/0.17/0.09/0.05 (computed 0.930/0.275/0.167/0.094/0.050) for p = 0, 0.5, 1, 2, 4 |
| L116 | `tan2014_p`, `tan2014_cd_from_c`, `tan2014_c_from_cd`, `tan2014_tune_cd` | unit-system check: L = m = EI = r = 1 returns Cd equal to the dimensionless optimum; inputs must be positive |
| derivation | `equivalent_linear_cd` | energy-equivalent linear Cd of a Cd v^alpha damper; equals Cd for alpha = 1; agrees with a numerical cycle-energy integral for alpha = 0.5 |
| L001 | `smith2007_two_regime_force`, `smith2007_continuity_C2`, `smith2007_total_response` | continuity, oddness, SRSS |

## Assumptions the paper does not settle (stated in the code)
- Lin's UM matrix B (Eq. 9) is not transcribed; the same physical model (two beam segments, continuity, moment jump kg x rotation) is solved directly. The sign of the moment jump is fixed by requiring the spring to stiffen (monotone frequencies, c-s limit as kg grows).
- Lin's "maximum roof displacement Sd(Tn, h0)" is taken as the participation factor times the SDOF spectral displacement for a roof-normalised shape. The paper does not print this factor.
- Smith prints the two damper laws but no C1, C2, F1 or threshold velocity, and does not say they are continuous. Continuity is an option of this repo (`smith2007_continuity_C2`).

## Not reproduced
- Tan 2014: Eq. 29 is for a LINEAR damper, so a nonlinear FVD needs `equivalent_linear_cd` at a chosen amplitude and frequency; the Tan position 0.51 is an outrigger height ratio, not a velocity exponent. The thesis Cd is not computed here because core EI, mass per height, column EA, outrigger arm and position come from the native model.
- Lin Table 6 modes 3 and 4 yield roof drifts (0.281 %, 0.021 %): this model gives 0.43 % and 0.025 %. Those modes stay elastic in the paper, so the SRSS is unaffected, but the paper's definition for them is not recovered.
- Lin's theta_max 0.588 % and mu 4.41: the design spectrum is not printed in the text, so no spectral result is compared. The tests check limiting behaviour (elastic when demand is small; more equivalent damping when it yields).
- Chen's mode-j continuation can jump branches at large c for higher modes; the exact optimum is verified for the first mode only.

## Limits
Chen's model is an ideal cantilever with one damper; Lin's is a uniform-mass core with a bilinear BRB outrigger. Neither is this asymmetric RC building. Nothing here changes a model or a default.

fvd_setup_from_literature chains the published FVD procedure for a damped outrigger: exponent in the 0.3-1.0 bracket (L115), Tan 2014 optimum linear Cd (L116), the energy-equivalent Cd at that exponent, and K = rho*Cd from the L158 damper-brace series rule. Its outputs go into the FVD_MAXWELL mapping fields K, Cd and alpha (kN, m, s). The core EI, mass, column EA, outrigger arm, frequency, device amplitude and brace stiffness must come from the native run; capacity, stroke and temperature checks are not included and the status stays a procedure result.
