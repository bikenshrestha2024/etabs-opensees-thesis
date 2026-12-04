# 00 — Work-order rename map

## Current mapping (2026-12-04)

The [complete 56-path migration map](../archive/launchers/20261204_numbering_baseline/README.md) supersedes the earlier mapping below for execution. All 34 current root launchers are listed in the [program index](programs/00_PROGRAM_INDEX.md). To run a retired name, use `python tools/run_workflow.py OLD_FILENAME.py`. The original mapping is retained as historical provenance; it is not a live executable index.

The compatibility command also accepts `01_START_ETABS_TO_OPENSEES.py` and `RUN_ETABS_TO_OPENSEES.py` from the earlier [startup archive](../archive/launchers/README.md). Both run `01_MAIN_GUI.py`. The 56-path map records the later numbering baseline.

## Historical mapping — pre-2026-12-04

| Original root executable filename | New preferred filename |
|---|---|
| `01_START_ETABS_TO_OPENSEES.py` | `01_MAIN_GUI.py` (2026-11-29; main aliases archived) |
| `02_MODEL_INPUTS_AND_READINESS.py` | `02_INPUT_READINESS.py` |
| `14_MATERIAL_PARAMETER_SETUP.py` | `03_MATERIAL_PARAMETER_SETUP.py` |
| `15_LITERATURE_MATERIAL_PROFILES.py` | `04_LITERATURE_MATERIAL_PROFILES.py` |
| `13_STEEL02_CALIBRATION.py` | `05_STEEL02_CALIBRATION.py` |
| `11_MATERIAL_DEVICE_VALIDATION.py` | `06_MATERIAL_DEVICE_VALIDATION.py` |
| `10_WALL_VALIDATION.py` | `07_WALL_VALIDATION.py` |
| `16_COMPONENT_RESULTS.py` | `08_COMPONENT_RESULTS.py` |
| `17_LITERATURE_COMPONENT_DEMO.py` | `09_LITERATURE_COMPONENT_DEMO.py` |
| `03_GRAVITY.py` | `10_GRAVITY.py` |
| `04_MODAL_ULS_SLS.py` | `11_MODAL_ULS_SLS.py` |
| `05_EQUIVALENT_STATIC.py` | `12_EQUIVALENT_STATIC.py` |
| `06_RESPONSE_SPECTRUM.py` | `13_RESPONSE_SPECTRUM.py` |
| `07_LINEAR_TIME_HISTORY.py` | `14_LINEAR_TIME_HISTORY.py` |
| `08_BUILDING_NONLINEAR_TRIAL.py` | `15_BUILDING_NONLINEAR_TRIAL.py` |
| `09_NONLINEAR_REVIEWED_MODEL.py` | `16_NONLINEAR_REVIEWED_MODEL.py` |
| `18_BUILDING_FULL_NONLINEAR.py` | `17_BUILDING_FULL_NONLINEAR.py` |
| `12_NONLINEAR_PERFORMANCE.py` | `18_NONLINEAR_PERFORMANCE.py` |
| `20_AUDIT_LOAD_CONNECTIONS.py` | `19_AUDIT_LOAD_CONNECTIONS.py` |
| `21_TRACE_FAILED_ELEMENT.py` | `20_TRACE_FAILED_ELEMENT.py` |

The original migration retained forwarding launchers. Four former main entry files are now [archived](../archive/launchers/README.md); other numbered analysis aliases remain unchanged. Preserved pre-change branch: [backup/pre-workorder-rename-20261103](https://github.com/bikenshrestha2024/opensees-nbc105-research/tree/backup/pre-workorder-rename-20261103). No internal modules, input histories or archived evidence were renamed. Native OpenSeesPy integration regression tests have not been run.
