# Numbered launch order

Canonical workflow: **[01_MAIN_GUI.py](../01_MAIN_GUI.py)**. Run this sole main launcher in Spyder or with Python from the repository root. [Retired main launchers](../archive/launchers/README.md) are historical evidence only.

This list is generated from `tools/audit_active_repository.py::CANONICAL`.
It provides one canonical entry per number; other numbered analysis aliases remain for compatibility.
Numbers locate modules; follow the engineering acceptance gates before execution.

| Order | Canonical launcher |
|---|---|
| 01 | [01_MAIN_GUI.py](../01_MAIN_GUI.py) |
| 02 | [02_INPUT_READINESS.py](../02_INPUT_READINESS.py) |
| 03 | [03_MATERIAL_PARAMETER_SETUP.py](../03_MATERIAL_PARAMETER_SETUP.py) |
| 04 | [04_LITERATURE_MATERIAL_PROFILES.py](../04_LITERATURE_MATERIAL_PROFILES.py) |
| 05 | [05_STEEL02_CALIBRATION.py](../05_STEEL02_CALIBRATION.py) |
| 06 | [06_MATERIAL_DEVICE_VALIDATION.py](../06_MATERIAL_DEVICE_VALIDATION.py) |
| 07 | [07_WALL_VALIDATION.py](../07_WALL_VALIDATION.py) |
| 08 | [08_COMPONENT_RESULTS.py](../08_COMPONENT_RESULTS.py) |
| 09 | [09_LITERATURE_COMPONENT_DEMO.py](../09_LITERATURE_COMPONENT_DEMO.py) |
| 10 | [10_GRAVITY.py](../10_GRAVITY.py) |
| 11 | [11_MODAL_ULS_SLS.py](../11_MODAL_ULS_SLS.py) |
| 12 | [12_EQUIVALENT_STATIC.py](../12_EQUIVALENT_STATIC.py) |
| 13 | [13_RESPONSE_SPECTRUM.py](../13_RESPONSE_SPECTRUM.py) |
| 14 | [14_LINEAR_TIME_HISTORY.py](../14_LINEAR_TIME_HISTORY.py) |
| 15 | [15_BUILDING_NONLINEAR_TRIAL.py](../15_BUILDING_NONLINEAR_TRIAL.py) |
| 16 | [16_NONLINEAR_REVIEWED_MODEL.py](../16_NONLINEAR_REVIEWED_MODEL.py) |
| 17 | [17_BUILDING_FULL_NONLINEAR.py](../17_BUILDING_FULL_NONLINEAR.py) |
| 18 | [18_NONLINEAR_PERFORMANCE.py](../18_NONLINEAR_PERFORMANCE.py) |
| 19 | [19_AUDIT_LOAD_CONNECTIONS.py](../19_AUDIT_LOAD_CONNECTIONS.py) |
| 20 | [20_TRACE_FAILED_ELEMENT.py](../20_TRACE_FAILED_ELEMENT.py) |
| 21 | [21_NLTHA_TRIAGE.py](../21_NLTHA_TRIAGE.py) |
| 22 | [22_NBC105_INPUT_SYNC.py](../22_NBC105_INPUT_SYNC.py) |
| 27 | [27_COMPARE_OUTRIGGERS.py](../27_COMPARE_OUTRIGGERS.py) |
| 29 | [29_NATIVE_DEVICE_BENCHMARK.py](../29_NATIVE_DEVICE_BENCHMARK.py) |
| 30 | [30_CALIBRATE_FVD_FROM_TEST.py](../30_CALIBRATE_FVD_FROM_TEST.py) |
| 32 | [32_NBC105_PAIR_SPECTRUM_AUDIT.py](../32_NBC105_PAIR_SPECTRUM_AUDIT.py) |
| 33 | [33_NBC105_VERTICAL_APPLICABILITY_REVIEW.py](../33_NBC105_VERTICAL_APPLICABILITY_REVIEW.py) |
| 34 | [34_NBC105_RC_DUAL_C_D_TARGETS.py](../34_NBC105_RC_DUAL_C_D_TARGETS.py) |
| 35 | [35_SOIL_C_NLTHA_PREFLIGHT.py](../35_SOIL_C_NLTHA_PREFLIGHT.py) |
| 36 | [36_SOIL_C_NLTHA_RUN_MATRIX.py](../36_SOIL_C_NLTHA_RUN_MATRIX.py) |
| 37 | [37_THESIS_EVIDENCE_DASHBOARD.py](../37_THESIS_EVIDENCE_DASHBOARD.py) |
| 38 | [38_DIRECT_EXISTING_NLTHA.py](../38_DIRECT_EXISTING_NLTHA.py) (alias for [tools/run_existing_nltha.py](../tools/run_existing_nltha.py)) |

[Program guides](../docs/programs/00_PROGRAM_INDEX.md) · [Engineering sequence](../00_READ_FIRST_RUN_ORDER.md) · [Excel workbooks](../excel/README.md)
