# NBC 105:2025 linear analysis load combinations

[Source](../../../../components/nbc105/linear_combination_schedule.py) · [Official NBC 105:2025, printed pp. 17–21 and 27](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=38)

The ESM and MRSM schedules use the same Clause 3 limit-state coefficient
functions and the converted model's unfactored pattern names. The schedules
cover strength gravity, the separate snow, liquid and earth-pressure actions,
parallel signed X and Y, nonparallel 100% plus 30% in both lead directions,
overturning, and the conditional vertical provision. Both accidental
eccentricities are listed for each active horizontal action. SLS rows refer
to the SLS earthquake action. Stability and factored gravity cases are ULS.
Working-stress design is a separate method under §3.7.

Ordinary and storage live patterns use their own §3.6 occupancy coefficients.
Roof live is part of the gravity strength rows (1.2 DL + 1.5 LL and
1.2 DL + 0.5 LL + S). By project decision (2026-12-19, closes OPEN_N1;
`docs/nbc105/PROJECT_DECLARATIONS.md` section 7), roof live is not taken in
any row that carries E: §3.6.1 DL + λLL ± E, §3.6.2 and §3.6.3
(`ROOF_LIVE_IN_SEISMIC_COMBINATIONS = False`). §3.6 (printed p. 20) prints λ
only for storage 0.6 and other usage 0.3. Table 5-1 (printed p. 30) gives
roof Nil in the seismic weight. The 1D+1L gravity benchmark
and IS 16700 initial P-Delta checks have their own purposes.

When project review establishes applicability, the model configuration can
carry `nbc105_linear_combinations` with `system` set to `parallel` or
`nonparallel`, `vertical_applicable` set to true or false, and
`additional_load_patterns` mapping source pattern names to `snow`,
`static liquid` or `earth pressure`. A reviewed `zoning_factor` may be
provided for the Studio preview. ESM and MRSM run exports use their actual
solver zoning input. Without an orientation decision, the schedule shows
the parallel branch when a geometry screen finds X/Y-aligned frame and
vertical-wall projections with braces or walls in both directions. Other
unconfirmed geometry shows both branches for review. A declared project
orientation takes precedence. A missing additional load or unclassified
source pattern remains visible with its readiness status.

Both Studio formats receive native static definitions for gravity rows
whose source inputs are bound. The Analysis case controls in both editions
also show the same full ESM/MRSM schedule for the current model. ESM and MRSM
run outputs carry a CSV snapshot. Tcl **Dynamic → RS Case** and
**Response Spectrum** open the existing GUI's linked MRSM controls. Saved
linked spectrum runs are available in **RS Results**.

The schedule identifies signed ESM input cases and separately identified
MRSM directional CQC peaks. Numerical combinations need response bases
with compatible stiffness, supports, geometry, load state and units.
CQC peaks are individual response quantities. Concurrent section action
vectors and member capacity checks still require separate evidence. ESM ULS
method eligibility follows §3.2.1. The schedule is input and coverage
evidence and leaves the existing solver and engineering gates in force.
The [linear foundation solver](linear_foundation_combinations.py.md)
uses this schedule to compute and publish the corresponding ULS support reactions.

`FOUNDATION_STATES` names the published result stage of each limit state, one for ULS and one for SLS.


## Linear core trials

For an existing run preserve the original inputs. In the case's `09_SOFTWARE_DIAGNOSTICS/Linear_Applicability.json`, record `model_sha256`, `model_config_sha256` and a `not_applicable` object mapping each confirmed exclusion (snow, static liquid, earth pressure or vertical) to a dated statement of authority and basis. Both Studio lists, the combined report and future foundation schedules use this decision only for previously unresolved cases. A conflicting positive declaration or different model identity fails the review. Omission leaves the question open. Historical solver schedules remain unchanged.

In `nbc105_linear_combinations`, use `additional_load_patterns` to map existing unfactored pattern names to `snow`, `static liquid` or `earth pressure`. Each key in `excluded_additional_actions` must be an unassigned action with its own nonempty project justification. Omit unknown actions. Set `vertical_applicable` only after a documented §4.3 review. A positive decision still requires a vertical response. Exclusions never create numerical reactions.
