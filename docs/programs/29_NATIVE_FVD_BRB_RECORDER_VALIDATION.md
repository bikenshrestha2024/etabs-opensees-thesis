# 29 — Native FVD and BRB recorder benchmark

**Run on Windows in the user's verified Python 3.12 OpenSeesPy/conda-forge environment:**

    python 29_NATIVE_DEVICE_BENCHMARK.py --output "D:/Thesis/Device_Benchmark"

The script constructs independent 3D two-node FVD and corotTruss BRB models and applies two seconds of sinusoidal external force. It records accepted displacement, velocity and queried OpenSees element forces. The FVD profile uses K=2000 kN/m, Cd=20 kN(s/m)^0.3, alpha=0.3; BRB uses an illustrative Steel02 law (Fy=350000 kN/m2, E0=200000000 kN/m2, A=0.001 m2). **These are arbitrary isolated numerical smoke-test values, not experimental calibration and not the thesis FVD settings.**

Supported documented recorders: twoNodeLink basicForce, basicDisplacement, localForce; corotTruss axialForce and deformations. Actual return shapes must be checked in the installed binary, especially for material stress/strain queries. The report includes raw force-velocity work but deliberately does NOT certify damping energy, sign convention, stiffness accuracy, BRB fatigue or physical specimen validation.

A native step must return zero and land on its scheduled time. On failure the launcher exits with status `2`, and `Native_Device_Benchmark_Report.json` records `FAILED_NATIVE_STEP`, the native return code, the step number and the last accepted time.

A missing required force query also exits with status `2` and reports `RECORDER_UNSUPPORTED`. The CSV retains all accepted samples. The optional two-value material query uses the element-specific argument order and preserves the returned values in `material_raw_response_1` and `material_raw_response_2`.

**Required next experiment:** independently benchmark a real FVD under cyclic controlled displacement using its measured force, relative velocity and stroke data, and calibrate Maxwell K, Cd, alpha using an actual measured file. Verify balance F*(udot) = elastic spring storage rate + dashpot dissipation using a consistent resisting-force sign; inspect full hysteresis and peak forces. For BRB, use coupon/core cyclic loops, explicit plastic displacement, compressive/tensile strength factors and fatigue life.

The Windows OpenSeesPy 3.8.0 replay produced 1,000 accepted samples for each isolated device. Both material queries returned two finite values at each sample. Laboratory calibration and force and energy sign checks remain open.

References: [twoNodeLink](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/TwoNodeLink.html); [corotTruss](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/CorotationalTruss.html); [OpenSees element recorder](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html).

## Independent BRB core-history comparison (optional)

    python 29_NATIVE_DEVICE_BENCHMARK.py --output Local_BRB_Comparison --brb-measured-csv measured_core.csv --brb-measured-config reviewed_config.json

The CSV has core_displacement_m and force_kN, at least 40 finite observations in chronological order, starting at zero displacement in a verified virgin core. The measured coordinate must be the yielding core extension, not actuator stroke. Configuration fields (no numerical defaults): test_id, calibration_test_id, calibration_sha256, measured_sha256, citation, geometry_source, yielding_core_displacement_verified=true, virgin_initial_state_verified=true, selection (existing BRB_STEEL02 mapping with reviewed parameters and citation), yielding_length_m, max_core_strain_increment, force_sign (+1 or -1), comparison_bounds (maximum_nrmse, maximum_peak_error, maximum_work_error). The calibration fingerprint must identify independent evidence; a hash and declaration do not prove physical independence. All numerical tolerances are explicitly reviewed. Native force is compared at original measured displacement points in acquisition order. No automatic parameter fitting or acceptance certification. See the cumulative FVD/BRB report for the candidate public experimental dataset.

## 2026-12-04 — finite response safeguard
Reject nonfinite nodal time/displacement/velocity/applied force before accepting a sample; preserve preceding accepted sample time and return `FAILED_NATIVE_STEP`. Nonfinite diagnostic force-velocity work returns `RECORDER_UNSUPPORTED`. Neither establishes force sign, calibration or building acceptance. Regression: `tests/verify_device_recording.py` (mock only).

### Rerun evidence protection
Select a fresh output location for each run. An existing device history or report blocks the run before native execution, including measured BRB mode. CSV and JSON files are created exclusively rather than truncated. This protects sequential reruns, not concurrent directory substitution; no physical or numerical settings change.
