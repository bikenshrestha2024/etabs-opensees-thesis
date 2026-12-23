# failure_evidence.py — source documentation

**Python source:** [components/nonlinear_time_history/failure_evidence.py](../../../../components/nonlinear_time_history/failure_evidence.py)
**Git baseline content SHA:** 18d17aed1b307d8fa50085772cc961236bf0d61a
**Subsystem:** Nonlinear transient model and research constitutive laws
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the nonlinear_time_history implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R02 R03 R04 R05 R06. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## V26 — preserve catastrophic first-step evidence (2026-11-15)

`snapshot_selected_state()` and `snapshot_failed_step()` now record nonfinite solver clocks without putting non-JSON numeric `NaN` or `Infinity` into the report. The legacy `time_s`/`analysis_time_s` remains a finite numeric when available and is `null` when nonfinite; the new `time_status`/`analysis_time_status` explicitly says `NONFINITE_NAN` or `NONFINITE_INFINITY`. A failed step's nonfinite clock therefore does **not** erase the diagnostic. The source and failure report JSON is written using the existing atomic run-output writer, avoiding partial replacement of the saved failure state.

A malformed, absent, symlinked, or duplicate-conflicting `element_map_path` now produces `element_map_status=INVALID_SOURCE_MAPPING` and a nonempty `element_map_error` while leaving the observed nonfinite element response captured. Such a report has no trusted source area mapping and **must not** infer the initiating wall/material failure. The accepted committed-state snapshot still must be captured **before** attempting a failed nonlinear step, preferably in a separate artifact; this code cannot reconstruct it afterward. `maximum_findings`/`max_values` bounds reject invalid or unreasonably large settings. Failed post-step data remain potentially contaminated.

Tests: `tests/verify_failure_evidence.py`; added to NLTHA Python quality workflow invocation. The test uses synthetic FakeOps and is not a reproduced 25-storey E-SFI solver failure.

**Native engineering reproduction remains open:** original affected element tag (historically 110280), exact source mesh SHA and wall/quad mapping, P-Delta/gravity preload state, ConcreteCM/SteelMPF/FSAM parameters, actual first accepted step/time and log traceback, isolated zero/X/Y/XY tests, connected-bay interface actions, and independent material calibration. Do not treat this recording fix as proof of root-cause resolution.

## Recovery guard scope
The shared nonlinear interval recovery caller sets `scan_all=True` even when `suspect_tags` is supplied. Selected live tags are queried first for evidence, but all live element tags and nodal displacement responses are screened before retry. Missing focused tags are reported. Standalone focused snapshots retain their narrower semantics. Unsupported/error responses are not proof of finite material states; this is a bounded numerical screen, not native constitutive validation.

### Zero-time Maxwell response during rollback

The native rollback resets the domain increment to zero and updates every
element. A previously moving Maxwell device then divides a velocity
difference by zero inside `ViscousDamper::setTrialStrain`. Its trial force
can become NaN even with the committed displacement, velocity, acceleration
and time restored. The first rejected iteration and the subsequent
zero-time force query describe different events. [OpenSees Domain rollback at
04ed155c](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/domain/domain/Domain.cpp#L2186-L2210) ·
[OpenSees Maxwell trial update at 04ed155c](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/uniaxial/ViscousDamper.cpp#L146-L176)

The Taylor RC pilot can rebuild the analysis and retry at a smaller positive
increment after this exact signature. The guard requires the native -3
return, a finite retained correction, the unchanged committed clock, and a
complete scan whose only nonfinite responses are all-NaN force queries of
the assembled Maxwell link tags. An all-NaN local force is eligible only
when the same link also reports all-NaN global force. A successful retry must pass a fresh
full-domain response scan before the normal accepted response recorders run.
The receipt records the completed recovery count.

The [1D native regression](../../../../tests/verify_failure_evidence.py)
tests damper exponents 0.4 and 1.0 with both a force of `800 sin(10t)`
and that force multiplied by `cos(19t)`, sampled every 0.01 s. On Windows
OpenSees 3.8.0, forcing rejection of the step from 0.19 to 0.20 s returned
−3 in all four cases. Time and nodal displacement, velocity and acceleration
were restored exactly while both damper end forces read NaN. After rebuilding
the analysis, the next 24 steps of 0.005 s matched a clean control through
0.31 s. The maximum absolute difference was zero across all six recorded
quantities in each case. This isolated check does not establish building
convergence or the cause of the original rejection.

## 2026-11-29 — exact source-map element identity

The failed-step source-map ingestion previously used `int(raw)` and therefore silently converted fractional, boolean and integral floating-point values into potentially unrelated solver element identities. Share the existing exact positive integer/decimal-string tag contract through a private single-tag utility. Retain the focused-selection limit of 16 unique tags, but do not apply it to the full source map. Invalid mapping still clears the inverse map and records INVALID_SOURCE_MAPPING, retaining observed nonfinite response evidence without source attribution. Existing conflict detection and solver scanning are unchanged. Actual isolated Python execution of the exact source-map ingestion block, with real temporary JSON files: 4/7 checks passed before and 7/7 after; compilation of both excerpts passed. Full production-module regression pending CI. No native solver or physical cause established.

## Nonlinear coupling pilot equation corrections

When the nonlinear algorithm returns -3, the Taylor coupling pilot
requests the last linear equation correction retained by OpenSees.
A bounded ranking maps the largest finite entries to native node tags
and one-based DOFs. One equation can map to several constrained nodes.
The report counts nonfinite entries and identifies an unavailable vector
or a missing convergence-test iteration. The check does not change the
convergence test or admit a rejected increment.

In a one-DOF transient test, OpenSees rolled the model back to the
committed time after rejection. The correction remained readable, but
the residual returned after the rollback was zero. Do not interpret that
post-rollback residual as equilibrium or the largest correction as proof
of a failing element. Compare the mapped DOFs with the connected native
elements and their accepted response histories.

[OpenSeesPy nodeDOFs](https://openseespydoc.readthedocs.io/en/latest/src/nodeDOFs.html) ·
[OpenSees NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html)

## Transformation equation ownership

The transient runner uses the Transformation handler. At an MP-constrained node the equation array contains local free entries followed by entries from the retained node. See [TransformationDOF_Group.cpp](https://github.com/OpenSees/OpenSees/blob/master/SRC/analysis/dof_grp/TransformationDOF_Group.cpp). For an XY diaphragm with six DOFs, the independent local coordinates are UZ, RX and RY. Read UX, UY and RZ once at the floor reference. Position in the reduced array alone cannot identify the original physical DOF. The native regression checks all nine equations of a two-joint floor against actual displacements, including a vertical force and rotations. The helper assumes one MP per dependent node, independent retained nodes and the Transformation handler. Recreate the map after each analysis rebuild. Earlier files with ambiguous equation labels require a separate review.

## Rejected-step table

`last_iterate_correction.square_sum` is the sum of squares of all finite entries. [Rejected steps](rejected_steps.py.md) uses it for the share of the largest entry. Older reports lack this field.

## Optional convergence history for future failed steps

When `snapshot_failed_step` receives return code `-3` with `include_equation_correction=True` and retains the correction, it also queries `ops.testNorm()` once. The read-only query happens before a new test or retry can replace the last trial. It does not change convergence settings, rollback eligibility or the recorded correction. Existing saved scans remain unchanged.

`last_iterate_correction.test_norms` holds the available prefix of finite, nonnegative native values in iteration order. Its length is the number of entries retained, bounded by the returned vector length, `test_iterations` and 256. A missing, failed, empty or invalid query yields JSON `null`. No extra values are inserted. Older reports lack this field.

The native test can initialize spare vector entries to zero and advance its counter on failure. A trailing entry may therefore be padding. The raw history preserves zeros within the retained prefix. The [M6 retry audit](../../../../tools/kobe_recovery/m6_retry_audit.py.md) limits the displayed prefix to the paired native warning's iteration count. A short prefix may omit the final test. Equal scalar norms do not establish a two-cycle, since they discard the directions and signs of the underlying correction vectors.
