# 29 — Native FVD and BRB recorder benchmark

**Run on Windows in the user's verified Python 3.12 OpenSeesPy/conda-forge environment:**

    python 11_NATIVE_DEVICE_BENCHMARK.py --output "D:/Thesis/Device_Benchmark"

The script constructs independent 3D two-node FVD and corotTruss BRB models and applies two seconds of sinusoidal external force. It records accepted displacement, velocity and queried OpenSees element forces. The FVD profile uses K=2000 kN/m, Cd=20 kN(s/m)^0.3, alpha=0.3; BRB uses an illustrative Steel02 law (Fy=350000 kN/m2, E0=200000000 kN/m2, A=0.001 m2). **These are arbitrary isolated numerical smoke-test values, not experimental calibration and not the thesis FVD settings.**

Supported documented recorders: twoNodeLink basicForce, basicDisplacement, localForce; corotTruss axialForce and deformations. Actual return shapes must be checked in the installed binary, especially for material stress/strain queries. The report includes raw force-velocity work but deliberately does NOT certify damping energy, sign convention, stiffness accuracy, BRB fatigue or physical specimen validation.

### Short cyclic response review

In `Native_Device_Benchmark_Report.json`, `force_displacement_evidence` records the interpolated internal force at each zero-stroke crossing and the largest force difference between opposite directions at that stroke. An exact recorded zero uses the first zero sample between opposite nonzero displacements. A touch without a sign change does not count. The force-gap field is blank when only one direction crossed zero. The signed integral is work along the recorded path. A path that ends at a different state can include a change in stored energy.

For the BRB, `material_strain_evidence` checks that the queried stress times core area equals the native axial force and that strain times gauge length equals the projected stroke. The report then gives `Fy/E0`, the first **accepted** sample at or beyond that nominal strain, and `max(abs(strain - stress/E0))`. Steel02 transitions smoothly. The nominal-strain crossing is a reproducible marker within the benchmark, and the strain decomposition corroborates the inelastic response. Missing or incompatible native material responses leave the strain evidence unverified. A force gap in the FVD illustrates its viscous loop. Its yielding field is marked inapplicable.

A native step must return zero and land on its scheduled time. On failure the launcher exits with status `2`, and `Native_Device_Benchmark_Report.json` records `FAILED_NATIVE_STEP`, the native return code, the step number and the last accepted time.

A missing required force query also exits with status `2` and reports `RECORDER_UNSUPPORTED`. The CSV retains all accepted samples. The optional two-value material query uses the element-specific argument order and preserves the returned values in `material_raw_response_1` and `material_raw_response_2`.

The diagnostic requires a finite positive time step and a duration that spans a whole number of steps. On a failed increment, the report links `<kind>_Partial_History.csv` if any preceding samples were accepted. The failed sample is excluded. Both partial and complete histories reserve the run location against reuse.

A native exception raised during an increment or subsequent response retrieval
retains the preceding history and traceback in the failure record. The return
code is null when the solver raised before returning one.

**Required next experiment:** independently benchmark a real FVD under cyclic controlled displacement using its measured force, relative velocity and stroke data, and calibrate Maxwell K, Cd, alpha using an actual measured file. Verify balance F*(udot) = elastic spring storage rate + dashpot dissipation using a consistent resisting-force sign; inspect full hysteresis and peak forces. For BRB, use coupon/core cyclic loops, explicit plastic displacement, compressive/tensile strength factors and fatigue life.

The Windows OpenSeesPy 3.8.0 replay produced 1,000 accepted samples for each isolated device. Both material queries returned two finite values at each sample. Laboratory calibration and force and energy sign checks remain open.

References: [twoNodeLink](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/TwoNodeLink.html); [corotTruss](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/CorotationalTruss.html); [OpenSees element recorder](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html).

## Independent BRB core-history comparison (optional)

    python 11_NATIVE_DEVICE_BENCHMARK.py --output Local_BRB_Comparison --brb-measured-csv measured_core.csv --brb-measured-config reviewed_config.json

The CSV has core_displacement_m and force_kN, at least 40 finite observations in chronological order, starting at zero displacement in a verified virgin core. The measured coordinate must be the yielding core extension, not actuator stroke. Configuration fields (no numerical defaults): test_id, calibration_test_id, calibration_sha256, measured_sha256, citation, geometry_source, yielding_core_displacement_verified=true, virgin_initial_state_verified=true, selection (existing BRB_STEEL02 mapping with reviewed parameters and citation), yielding_length_m, max_core_strain_increment, force_sign (+1 or -1), comparison_bounds (maximum_nrmse, maximum_peak_error, maximum_work_error). The calibration fingerprint must identify independent evidence; a hash and declaration do not prove physical independence. All numerical tolerances are explicitly reviewed. Native force is compared at original measured displacement points in acquisition order. No automatic parameter fitting or acceptance certification. See the cumulative FVD/BRB report for the candidate public experimental dataset.

## 2026-12-04 — finite response safeguard
Reject nonfinite nodal time/displacement/velocity/applied force before accepting a sample; preserve preceding accepted sample time and return `FAILED_NATIVE_STEP`. Nonfinite diagnostic force-velocity work returns `RECORDER_UNSUPPORTED`. Neither establishes force sign, calibration or building acceptance. Regression: `tests/verify_device_recording.py` (mock only).

### Rerun evidence protection
Select a fresh output location for each run. An existing device history or report blocks the run before native execution, including measured BRB mode. CSV and JSON files are created exclusively rather than truncated. This protects sequential reruns, not concurrent directory substitution; no physical or numerical settings change.


## 2026-12-05 — Module 11 measured BRB replay preflight

Baseline `817bc6b2c90109d74b16f8230cee27f4f91dac50`, launcher blob `29547f1fc2ea91a36b53fb8778c188ba3356fbf5`. Complete primary launcher source inspected; relevant sections of devices.py, mapping_audit.py, output_contract.py, existing recorder and native-device law tests, Tcl audit, CI and project contracts inspected. Not a complete semantic review of transitive dependencies. Scope: isolated kN-m-s benchmark; EDB/workbook not used. The existing replay subdivision formula n=max(1,ceil(abs(delta_u)/(L*h))) is unchanged for valid representable schedules. L [m] is verified yielding length and h [-] is caller-declared strain increment. Compute L*h once, reject zero/nonfinite product, consume ordered adjacent pairs without a sequence slice and check the existing one-million-step budget as each segment is planned. Repeated points still count as one scheduled slot, consistent with the previous budget. Nonfinite ratios or excess budgets are rejected before ops.wipe(). No material, force sign, solver tolerance, or output-schema changes.

Local isolated copied schedule red/green replay on Python 3.13.5: baseline 4 failed/1 passed, corrected 5 passed. Actual repository tests added in tests/verify_device_recording.py, including exact-limit and native-domain-not-mutated assertions; their execution is pending CI. Exact counts matched for 40,000 synthetic segments, seeded random 11. Local 21 timing repetitions, valid 40,000-segment schedule (three calls per repetition): baseline median 0.00415236 s, candidate 0.00469038 s (about 13% slower; no valid-path speedup claim). For an already allocated 200,002-point sequence exceeding the budget on its first segment, median baseline 0.02051864 s vs candidate 0.000000601 s (21 individual timings). This measures schedule preparation only, not CSV ingestion, native analysis, memory or end-to-end replay. The input tuple is still validated in replay_measured_brb before planning. No native binary was available locally; the existing Tcl CI workflow does not run this Python launcher directly. Remaining checks include native force orientation/energy balance, preserving partial accepted histories, exact requested duration for custom benchmark time grids, and experimental G06 acceptance. SOURCE_CHECKED (focused scope); NUMERICALLY_CONVERGED, ETABS_OPENSEES_MATCHED, EXPERIMENT_VALIDATED, CODE_ACCEPTED: NOT_VERIFIED for this change.
