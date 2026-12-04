# 2026-12-04 — Root launcher numbering migration baseline

**Status: READ-ONLY BASELINE; migration not executed.** Baseline commit [`ba996e9d16a9f2fd276c0d4307c1d5a0fef211e4`](https://github.com/bikenshrestha2024/etabs-opensees-thesis/commit/ba996e9d16a9f2fd276c0d4307c1d5a0fef211e4), tree `1ea499bc04f7f52f68c4faf30ca23812fab6b2db`. All 4740 tree entries were enumerated without truncation; this is a filename/blob inventory, not a semantic audit of each file.

| Metric | Count |
|---|---:|
| Number-prefixed root Python files (includes 01.py) | 56 |
| Existing registered canonical launchers | 32 |
| Source-inspected forwarding aliases | 21 |
| Source-inspected independent operations absent from current canonical list | 3 |
| Duplicate root prefix groups | 21 |
| Missing root prefix groups | 6 |

Duplicate prefixes: 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22. Missing: 23, 24, 25, 26, 28, 31. The existing audit's regex omits 01.py; the current canonical list does not include the three independent operations listed below. This frozen snapshot is not a second authoritative workflow registry.

## Confirmed findings

- Both 01.py and 01_WORKFLOW_START.py forward to 01_MAIN_GUI.py. The other 19 compatibility entries forward via runpy, including import-time namespace forwarding. Removing these before migrating import and CLI consumers would break documented compatibility contracts.
- 08_EXPORT_MATERIAL_SECTION_LIBRARY.py calls components.sections.library_excel.export_material_section_library. It is not a forwarding alias.
- 09_ORGANIZE_ETABS_EXPORT.py calls export_mirror, write_stage_index and write_folder_audit; 22_AUDIT_EXPORT_FOLDERS.py separately provides audit-only, optional mirror and skip-hash modes. Shared ownership does not establish identical CLI behavior. Retain both until an explicit behavior-equivalence test supports consolidation.
- Existing tools/audit_active_repository.py CANONICAL and docs/programs/00_PROGRAM_INDEX.md are the current navigation source; engineering/registry/CANONICAL_MODULES.csv tracks engineering ownership, not display order. Do not introduce a competing live registry.
- Open PRs #429, #427 and #410 affect Stage 01, 22/27/29 and 38; rebase and inspect actual changed paths before any filename migration. Existing tests/verify_active_repository_audit.py deliberately asserts old names, aliases and invocation behavior.

## Provisional candidate order (not active)

The table is a collision-free candidate display order, not a verified dependency graph or a requirement to run all preceding tools. No filename, CLI, guide or solver has been changed by this baseline. Resolve shared-operation consolidation and dependency evidence before adopting this table.

| Existing operation | Candidate filename |
|---|---|
| `01_MAIN_GUI.py` | `01_MAIN_GUI.py` |
| `02_INPUT_READINESS.py` | `02_INPUT_READINESS.py` |
| `09_ORGANIZE_ETABS_EXPORT.py` | `03_ORGANIZE_ETABS_EXPORT.py` |
| `22_AUDIT_EXPORT_FOLDERS.py` | `04_AUDIT_EXPORT_FOLDERS.py` |
| `22_NBC105_INPUT_SYNC.py` | `05_NBC105_INPUT_SYNC.py` |
| `03_MATERIAL_PARAMETER_SETUP.py` | `06_MATERIAL_PARAMETER_SETUP.py` |
| `04_LITERATURE_MATERIAL_PROFILES.py` | `07_LITERATURE_MATERIAL_PROFILES.py` |
| `05_STEEL02_CALIBRATION.py` | `08_STEEL02_CALIBRATION.py` |
| `30_CALIBRATE_FVD_FROM_TEST.py` | `09_CALIBRATE_FVD_FROM_TEST.py` |
| `06_MATERIAL_DEVICE_VALIDATION.py` | `10_MATERIAL_DEVICE_VALIDATION.py` |
| `29_NATIVE_DEVICE_BENCHMARK.py` | `11_NATIVE_DEVICE_BENCHMARK.py` |
| `07_WALL_VALIDATION.py` | `12_WALL_VALIDATION.py` |
| `08_EXPORT_MATERIAL_SECTION_LIBRARY.py` | `13_EXPORT_MATERIAL_SECTION_LIBRARY.py` |
| `08_COMPONENT_RESULTS.py` | `14_COMPONENT_RESULTS.py` |
| `09_LITERATURE_COMPONENT_DEMO.py` | `15_LITERATURE_COMPONENT_DEMO.py` |
| `19_AUDIT_LOAD_CONNECTIONS.py` | `16_AUDIT_LOAD_CONNECTIONS.py` |
| `10_GRAVITY.py` | `17_GRAVITY.py` |
| `11_MODAL_ULS_SLS.py` | `18_MODAL_ULS_SLS.py` |
| `34_NBC105_RC_DUAL_C_D_TARGETS.py` | `19_NBC105_RC_DUAL_C_D_TARGETS.py` |
| `32_NBC105_PAIR_SPECTRUM_AUDIT.py` | `20_NBC105_PAIR_SPECTRUM_AUDIT.py` |
| `33_NBC105_VERTICAL_APPLICABILITY_REVIEW.py` | `21_NBC105_VERTICAL_APPLICABILITY_REVIEW.py` |
| `12_EQUIVALENT_STATIC.py` | `22_EQUIVALENT_STATIC.py` |
| `13_RESPONSE_SPECTRUM.py` | `23_RESPONSE_SPECTRUM.py` |
| `14_LINEAR_TIME_HISTORY.py` | `24_LINEAR_TIME_HISTORY.py` |
| `20_TRACE_FAILED_ELEMENT.py` | `25_TRACE_FAILED_ELEMENT.py` |
| `21_NLTHA_TRIAGE.py` | `26_NLTHA_TRIAGE.py` |
| `15_BUILDING_NONLINEAR_TRIAL.py` | `27_BUILDING_NONLINEAR_TRIAL.py` |
| `16_NONLINEAR_REVIEWED_MODEL.py` | `28_NONLINEAR_REVIEWED_MODEL.py` |
| `35_SOIL_C_NLTHA_PREFLIGHT.py` | `29_SOIL_C_NLTHA_PREFLIGHT.py` |
| `36_SOIL_C_NLTHA_RUN_MATRIX.py` | `30_SOIL_C_NLTHA_RUN_MATRIX.py` |
| `17_BUILDING_FULL_NONLINEAR.py` | `31_BUILDING_FULL_NONLINEAR.py` |
| `38_DIRECT_EXISTING_NLTHA.py` | `32_DIRECT_EXISTING_NLTHA.py` |
| `18_NONLINEAR_PERFORMANCE.py` | `33_NONLINEAR_PERFORMANCE.py` |
| `27_COMPARE_OUTRIGGERS.py` | `34_COMPARE_OUTRIGGERS.py` |
| `37_THESIS_EVIDENCE_DASHBOARD.py` | `35_THESIS_EVIDENCE_DASHBOARD.py` |

## Verified old forwarding targets

| Current forwarding file | Actual target at baseline | Candidate destination |
|---|---|---|
| `01.py` | `01_MAIN_GUI.py` | `01_MAIN_GUI.py` |
| `01_WORKFLOW_START.py` | `01_MAIN_GUI.py` | `01_MAIN_GUI.py` |
| `02_MODEL_INPUTS_AND_READINESS.py` | `02_INPUT_READINESS.py` | `02_INPUT_READINESS.py` |
| `03_GRAVITY.py` | `10_GRAVITY.py` | `17_GRAVITY.py` |
| `04_MODAL_ULS_SLS.py` | `11_MODAL_ULS_SLS.py` | `18_MODAL_ULS_SLS.py` |
| `05_EQUIVALENT_STATIC.py` | `12_EQUIVALENT_STATIC.py` | `22_EQUIVALENT_STATIC.py` |
| `06_RESPONSE_SPECTRUM.py` | `13_RESPONSE_SPECTRUM.py` | `23_RESPONSE_SPECTRUM.py` |
| `07_LINEAR_TIME_HISTORY.py` | `14_LINEAR_TIME_HISTORY.py` | `24_LINEAR_TIME_HISTORY.py` |
| `08_BUILDING_NONLINEAR_TRIAL.py` | `15_BUILDING_NONLINEAR_TRIAL.py` | `27_BUILDING_NONLINEAR_TRIAL.py` |
| `09_NONLINEAR_REVIEWED_MODEL.py` | `16_NONLINEAR_REVIEWED_MODEL.py` | `28_NONLINEAR_REVIEWED_MODEL.py` |
| `14_MATERIAL_PARAMETER_SETUP.py` | `03_MATERIAL_PARAMETER_SETUP.py` | `06_MATERIAL_PARAMETER_SETUP.py` |
| `15_LITERATURE_MATERIAL_PROFILES.py` | `04_LITERATURE_MATERIAL_PROFILES.py` | `07_LITERATURE_MATERIAL_PROFILES.py` |
| `13_STEEL02_CALIBRATION.py` | `05_STEEL02_CALIBRATION.py` | `08_STEEL02_CALIBRATION.py` |
| `11_MATERIAL_DEVICE_VALIDATION.py` | `06_MATERIAL_DEVICE_VALIDATION.py` | `10_MATERIAL_DEVICE_VALIDATION.py` |
| `10_WALL_VALIDATION.py` | `07_WALL_VALIDATION.py` | `12_WALL_VALIDATION.py` |
| `16_COMPONENT_RESULTS.py` | `08_COMPONENT_RESULTS.py` | `14_COMPONENT_RESULTS.py` |
| `17_LITERATURE_COMPONENT_DEMO.py` | `09_LITERATURE_COMPONENT_DEMO.py` | `15_LITERATURE_COMPONENT_DEMO.py` |
| `18_BUILDING_FULL_NONLINEAR.py` | `17_BUILDING_FULL_NONLINEAR.py` | `31_BUILDING_FULL_NONLINEAR.py` |
| `12_NONLINEAR_PERFORMANCE.py` | `18_NONLINEAR_PERFORMANCE.py` | `33_NONLINEAR_PERFORMANCE.py` |
| `20_AUDIT_LOAD_CONNECTIONS.py` | `19_AUDIT_LOAD_CONNECTIONS.py` | `16_AUDIT_LOAD_CONNECTIONS.py` |
| `21_TRACE_FAILED_ELEMENT.py` | `20_TRACE_FAILED_ELEMENT.py` | `25_TRACE_FAILED_ELEMENT.py` |

## Reproducibility and migration gates

The [frozen JSON inventory](20261204_NUMBERING_MIGRATION_BASELINE.json) includes all 56 root paths, Git blob SHA-1 identities, byte sizes, classifications, current targets and proposed destinations. These are Git blob identities, not computed raw-file SHA-256 hashes. Coverage, target existence, candidate uniqueness and tree truncation were checked against the baseline Git tree. Source review covered the 21 forwarders and three unregistered operations, plus the main GUI, canonical audit, audit regression and navigation documentation. Remaining semantic/dependency review is not verified.

Before migration: run the existing repository inventory, establish actual import/dynamic dispatch/reverse dependency coverage, reconcile open PRs, inspect unnumbered commands and guide ownership, and preserve baseline native results. Migrate writer/reader references atomically; validate CLI/import behavior, Windows/Spyder GUI, docs links and existing tests. Maintain stable semantic engineering identifiers distinct from display numbers and output-folder stages. Only after the compatibility migration passes, enforce strict continuous numbering in the existing audit and CI. Never modify historical evidence or physical model tags to achieve renumbering.

**Physical contract:** 32 physical supports + 44 mesh points; 100% full gravity DL, LL and assigned roof LL; NBC 105:2025 Table 5-1 category-specific seismic weight separate; eight matched Soil-C pairs and M0–M6 unchanged. Source EDB/workbook SHA and native model verification unavailable. No engineering assumptions, source data, numerical outputs or solver code changed. No test-suite, native ETABS/OpenSees, GUI launch or performance improvement claimed. The current repository remains unrenumbered.
