# compute_fiber_effective_stiffness.py — source documentation

**Python source:** [tools/compute_fiber_effective_stiffness.py](../../../tools/compute_fiber_effective_stiffness.py)
**Outputs:** [docs/validation/20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md](../../validation/20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md) and `.json`

## What it does
Runs a monotonic moment-curvature analysis (OpenSees `zeroLengthSection`, axial load first, then curvature control) on the repo's RC fiber sections (`components/sections/definitions.py`) with the research-baseline materials, and reports the first-yield secant stiffness EI = My1/phi_y1 as a fraction of Ec Ig, next to PEER TBI 2017 Table 4-3 (columns 0.7, beams 0.3 for MCER). Core cases: unconfined, confined Concrete01, confined Concrete04. Strength bases: 24 MPa (M30 x 0.8) and the OpenSees primer 34.47 MPa. It restores `RC_SECTION_CONFIG` after each run.

## Verification
`tests/test_fiber_effective_stiffness.py` checks that an elastic fiber section returns E Ig (error 6e-4 from discretization), that first yield is found and stiffness rises with axial load, that the Concrete01 confined core is softer than unconfined while Concrete04 is not, that the repo configuration is unchanged by a run, and that the stored report equals a fresh run.

## Limits
Section calculation only: no validation, no acceptance. Column axial loads come from a 1.0 D + 1.0 L gravity solve of a container rebuild (`docs/validation/20261202_COLUMN_AXIAL_1D1L_REBUILT.json`, applied 320047.79 kN against 311367.31 kN in the primary run; produced by `tools/extract_column_axial_1d1l.py`), so they are approximate and not native-accepted. Beam local-axis orientation was not extracted from the building model, so both beam axes are shown. The TBI table's intended use was not studied. Registered in the [concrete parameter register](../../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md) rows C10 and C13.

[Module documentation index](../00_SOURCE_GUIDE_INDEX.md)

## Matched-profile section probes

The archived default sweep and its generated JSON/Markdown are preserved. `run_case` also accepts `UNCONFINED_CONSISTENT`, `CONSISTENT_CONCRETE01`, and `CONSISTENT_CONCRETE04` for columns, using the exact shared production confinement helpers and common hoop-centreline geometry. Unknown cases and confined beam requests fail explicitly. The native OpenSeesPy import is deferred until moment-curvature execution; a saved-report summary can be evaluated without initializing the native solver. This avoids unnecessary native startup for the parameter register and does not alter the archived calculation. Native tests exercise all three matched section probes and their common cover geometry; no claim of building-level calibration. See [material options](../components/sections/column_confinement_option.py.md) and [concrete parameter register](../../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md).
