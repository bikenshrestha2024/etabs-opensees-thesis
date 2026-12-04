# damped_outrigger_chen_2010.py

[REF L033] Chen, McFarland, Wang, Spencer and Bergman (2010), J. Struct. Eng. 136(11):1435-1443, DOI 10.1061/(ASCE)ST.1943-541X.0000247. Cantilever beam with one intermediate viscous rotational damper as a model of a damped outrigger.

## Contents
- Eq. 11 (`nondimensional_damping`, inverse), Eq. 27 (`peak_positions`), Eqs. 44-49 (`first_mode_approximation`), Eq. 50 (`xi_max_fit`), Eq. 51 (`c_opt_fit`). Coefficients in `verified_source_values` as `chen2010.*` (PUBLISHED_CALIBRATED).
- `exact_complex_frequency` / `damping_ratio`: independent re-derivation from Eqs. 10-13 (not a transcription of Eqs. 15-18), used only to check the published fits.
- Equations were read from the rendered pages 3-9 of the PDF.

## Verified
- Undamped roots reproduce Table 1 clamped-free values (1.875, 4.694, 7.855); a very stiff damper reproduces the clamped-sliding root 2.365.
- The exact solution gives xi = 0.93 at alpha 0.51, c 0.47, the value the paper quotes; Eq. 50 gives 0.93 and Eq. 51 at alpha 1 agrees with the exact optimum within 0.04.
- The first-mode Taylor approximation at c -> 0 gives 2 sqrt(3) = 3.464 against 3.516 (1.5 percent, inherent to the truncation) and stays within the paper's stated underestimate for the cases tested.
Tests: `tests/test_chen_2010_damped_outrigger_20261204.py`.

## Applicability
APPLICABLE_FOR_COMPONENT_VALIDATION and early design insight only: uniform core, one damper, linear viscous law, no outrigger-column flexibility, symmetric planar beam. The thesis building (asymmetric plan, FVD with exponent alpha below 1, several outriggers) is outside this model; no production model consumes the module and no ETABS-OpenSees acceptance is implied. Nonlinear FVD needs an equivalent linear coefficient not provided here.
