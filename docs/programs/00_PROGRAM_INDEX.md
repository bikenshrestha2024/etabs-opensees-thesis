# 00 — Numbered program index

The root launchers run from 01 through 47. Start with `01_MAIN_GUI.py` and use the engineering dependency map to choose analysis prerequisites. Run `python tools/run_workflow.py OLD_FILENAME.py` for commands in the [historical filename map](../../archive/launchers/20261204_numbering_baseline/README.md). Historical engineering evidence retains its original stage numbers.

Module 37 **OpenSees Studio** opens an assembled ETABS export in Studio's viewport and provides the **Numbered operations** tab for every launcher in this index. Module 35 **Verification Studio** runs the B01–B12 thesis benchmarks. [OpenSees Studio setup and usage](OPENSEES_STUDIO.md)

For commands that need a saved console log and process receipt, use the [launcher diagnostics option](../../launchers/README.md#save-a-launcher-log-and-receipt).

In the workbench, select an export and choose **Export operation timings**. Open `09_SOFTWARE_DIAGNOSTICS/Operation_Timings.xlsx` to sort measured operations by duration, module, and outcome. The Ranking sheet groups repeated operations. The Operations sheet includes individual runs and UI dispatch times. A batch and its phases can overlap, so use each row's elapsed duration when locating a bottleneck. [Timing source guide](../source/components/shared/timing.py.md)

| Step | Launcher | Guide | Function |
|---|---|---|---|
| 01 | [`01_MAIN_GUI.py`](../../01_MAIN_GUI.py) | [Guide](01_MAIN_GUI.md) | Sole main ETABS-to-OpenSees workbench launcher. |
| 02 | [`02_INPUT_READINESS.py`](../../02_INPUT_READINESS.py) | [Guide](02_INPUT_READINESS.md) | Input and export reconciliation |
| 03 | [`03_ORGANIZE_ETABS_EXPORT.py`](../../03_ORGANIZE_ETABS_EXPORT.py) | [Guide](../source/components/inputs/export_mirror.py.md) | Organize verified ETABS exports |
| 04 | [`04_AUDIT_EXPORT_FOLDERS.py`](../../04_AUDIT_EXPORT_FOLDERS.py) | [Guide](../source/components/inputs/folder_audit.py.md) | Audit export folders and optional mirror |
| 05 | [`05_NBC105_INPUT_SYNC.py`](../../05_NBC105_INPUT_SYNC.py) | [Guide](22_NBC105_OPENSEES_FIRST_INPUT_SYNC.md) | Synchronize NBC inputs from current OpenSees and reviewed sources |
| 06 | [`06_MATERIAL_PARAMETER_SETUP.py`](../../06_MATERIAL_PARAMETER_SETUP.py) | [Guide](03_MATERIAL_PARAMETER_SETUP.md) | Material parameter configuration |
| 07 | [`07_LITERATURE_MATERIAL_PROFILES.py`](../../07_LITERATURE_MATERIAL_PROFILES.py) | [Guide](04_LITERATURE_MATERIAL_PROFILES.md) | Published specimen parameters |
| 08 | [`08_STEEL02_CALIBRATION.py`](../../08_STEEL02_CALIBRATION.py) | [Guide](05_STEEL02_CALIBRATION.md) | Steel02 experimental calibration |
| 09 | [`09_CALIBRATE_FVD_FROM_TEST.py`](../../09_CALIBRATE_FVD_FROM_TEST.py) | [Guide](30_FVD_EXPERIMENTAL_CALIBRATION.md) | Fit FVD parameters to supplied experimental data |
| 10 | [`10_MATERIAL_DEVICE_VALIDATION.py`](../../10_MATERIAL_DEVICE_VALIDATION.py) | [Guide](06_MATERIAL_DEVICE_VALIDATION.md) | Materials, FVD and BRB benchmark tests |
| 11 | [`11_NATIVE_DEVICE_BENCHMARK.py`](../../11_NATIVE_DEVICE_BENCHMARK.py) | [Guide](29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md) | Native FVD/BRB recorder benchmark |
| 12 | [`12_WALL_VALIDATION.py`](../../12_WALL_VALIDATION.py) | [Guide](07_WALL_VALIDATION.md) | Shear wall numerical and experimental checks |
| 13 | [`13_EXPORT_MATERIAL_SECTION_LIBRARY.py`](../../13_EXPORT_MATERIAL_SECTION_LIBRARY.py) | [Guide](../source/components/sections/library_excel.py.md) | Export material/section workbook |
| 14 | [`14_COMPONENT_RESULTS.py`](../../14_COMPONENT_RESULTS.py) | [Guide](08_COMPONENT_RESULTS.md) | Component result inspection |
| 15 | [`15_LITERATURE_COMPONENT_DEMO.py`](../../15_LITERATURE_COMPONENT_DEMO.py) | [Guide](09_LITERATURE_COMPONENT_DEMO.md) | Literature component demonstrations |
| 16 | [`16_AUDIT_LOAD_CONNECTIONS.py`](../../16_AUDIT_LOAD_CONNECTIONS.py) | [Guide](19_AUDIT_LOAD_CONNECTIONS.md) | Load-path and connectivity audit |
| 17 | [`17_GRAVITY.py`](../../17_GRAVITY.py) | [Guide](10_GRAVITY.md) | Gravity equilibrium and reactions |
| 18 | [`18_MODAL_ULS_SLS.py`](../../18_MODAL_ULS_SLS.py) | [Guide](11_MODAL_ULS_SLS.md) | Modal ULS and SLS analysis |
| 19 | [`19_NBC105_RC_DUAL_C_D_TARGETS.py`](../../19_NBC105_RC_DUAL_C_D_TARGETS.py) | [Guide](34_NBC105_RC_DUAL_SOIL_C_D_TARGETS.md) | Generate distinct RC-dual Soil C and D targets |
| 20 | [`20_NBC105_PAIR_SPECTRUM_AUDIT.py`](../../20_NBC105_PAIR_SPECTRUM_AUDIT.py) | [Guide](32_NBC105_PAIR_SPECTRUM_AUDIT.md) | Audit paired motion spectra and scaling evidence |
| 21 | [`21_NBC105_VERTICAL_APPLICABILITY_REVIEW.py`](../../21_NBC105_VERTICAL_APPLICABILITY_REVIEW.py) | [Guide](33_NBC105_XY_YX_VERTICAL_AND_SCALE_GUIDE.md) | Review XY/YX and vertical-action applicability |
| 22 | [`22_EQUIVALENT_STATIC.py`](../../22_EQUIVALENT_STATIC.py) | [Guide](12_EQUIVALENT_STATIC.md) | NBC 105 equivalent static forces |
| 23 | [`23_RESPONSE_SPECTRUM.py`](../../23_RESPONSE_SPECTRUM.py) | [Guide](13_RESPONSE_SPECTRUM.md) | MRSM response spectrum analysis |
| 24 | [`24_LINEAR_TIME_HISTORY.py`](../../24_LINEAR_TIME_HISTORY.py) | [Guide](14_LINEAR_TIME_HISTORY.md) | Linear ground-motion analysis |
| 25 | [`25_TRACE_FAILED_ELEMENT.py`](../../25_TRACE_FAILED_ELEMENT.py) | [Guide](20_TRACE_FAILED_ELEMENT.md) | Trace failed solver element |
| 26 | [`26_NLTHA_TRIAGE.py`](../../26_NLTHA_TRIAGE.py) | [Guide](21_NLTHA_TRIAGE.md) | NLTHA isolated diagnostic configuration and evidence review |
| 27 | [`27_BUILDING_NONLINEAR_TRIAL.py`](../../27_BUILDING_NONLINEAR_TRIAL.py) | [Guide](15_BUILDING_NONLINEAR_TRIAL.md) | Short nonlinear diagnostic trial |
| 28 | [`28_NONLINEAR_REVIEWED_MODEL.py`](../../28_NONLINEAR_REVIEWED_MODEL.py) | [Guide](16_NONLINEAR_REVIEWED_MODEL.md) | Reviewed nonlinear building model |
| 29 | [`29_SOIL_C_NLTHA_PREFLIGHT.py`](../../29_SOIL_C_NLTHA_PREFLIGHT.py) | [Guide](35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md) | Preflight Soil C motion and model evidence |
| 30 | [`30_SOIL_C_NLTHA_RUN_MATRIX.py`](../../30_SOIL_C_NLTHA_RUN_MATRIX.py) | [Guide](36_SOIL_C_M0_M6_RUN_MATRIX.md) | Plan the Soil C M0-M6 run matrix; does not run analyses |
| 31 | [`31_DIRECT_EXISTING_NLTHA.py`](../../31_DIRECT_EXISTING_NLTHA.py) | [Guide](38_DIRECT_EXISTING_MODEL_NLTHA.md) | Launch the existing exported-model native NLTHA solver; only full source-verified XY/YX histories count as numerical screens |
| 32 | [`32_NONLINEAR_PERFORMANCE.py`](../../32_NONLINEAR_PERFORMANCE.py) | [Guide](18_NONLINEAR_PERFORMANCE.md) | Performance criteria and results |
| 33 | [`33_COMPARE_OUTRIGGERS.py`](../../33_COMPARE_OUTRIGGERS.py) | [Guide](27_M0_M6_OUTRIGGER_COMPARISON.md) | Compare completed M0-M6 cases with identity and completion gates |
| 34 | [`34_THESIS_EVIDENCE_DASHBOARD.py`](../../34_THESIS_EVIDENCE_DASHBOARD.py) | [Guide](37_THESIS_EVIDENCE_DASHBOARD.md) | Inspect evidence status and hashes; does not approve results |
| 35 | [`35_VERIFICATION_STUDIO.py`](../../35_VERIFICATION_STUDIO.py) | [Guide](35_VERIFICATION_STUDIO.md) | Run independent B01–B12 verification benchmarks |
| 36 | [`36_GROUND_MOTION_PROVENANCE.py`](../../36_GROUND_MOTION_PROVENANCE.py) | [Guide](36_GROUND_MOTION_PROVENANCE.md) | Audit original and matched waveform provenance |
| 37 | [`37_OPENSEES_STUDIO.py`](../../37_OPENSEES_STUDIO.py) | [Guide](OPENSEES_STUDIO.md) | Inspect converted models in Studio and open the case's existing analysis and results tools |
| 38 | [`38_STIFFNESS_CONDITIONING.py`](../../38_STIFFNESS_CONDITIONING.py) | [Guide](STIFFNESS_CONDITIONING.md) | Check the stiffness matrix for ill-conditioning: zero or negative diagonals, stiffness contrast, condition number and the nodes that control it; diagnostic, not acceptance |
| 39 | [`39_NODAL_TRANSFER.py`](../../39_NODAL_TRANSFER.py) | [Guide](NODAL_TRANSFER.md) | Check node-to-node and element-to-element force transfer: node balance, diaphragm transfer to the master, and the force each element family (wall, coupling beam, column, FVD) delivers at shared nodes and supports; diagnostic, not acceptance |
| 40 | [`40_STIFFNESS_SENSITIVITY.py`](../../40_STIFFNESS_SENSITIVITY.py) | [Guide](STIFFNESS_SENSITIVITY.md) | Vary wall, column, beam and slab stiffness to NBC 105:2025 Table 3-1 and IS 16700:2023 Table 5 targets (or user variants such as coupling beams or FVD stiffness) and report the change in periods, drifts, storey stiffness and base-shear shares; diagnostic, not acceptance |
| 41 | [`41_STOREY_STIFFNESS.py`](../../41_STOREY_STIFFNESS.py) | [Guide](STOREY_STIFFNESS.md) | Plot storey stiffness against height and flag soft storeys under NBC 105:2025 §5.4.1.2 (below 70% of the storey above or 80% of the mean of the three above), from the model review or a launcher 40 or M6 storey table; diagnostic, not acceptance |
| 42 | [`42_STIFFNESS_CHANGE.py`](../../42_STIFFNESS_CHANGE.py) | [Guide](STIFFNESS_CHANGE.md) | Track stiffness change through completed NLTHA runs: peak-to-peak secant stiffness of each half cycle for base shear against roof (X, Y) and each FVD or BRB, with the ratio to a reference and a period-elongation indicator; reads recorded files only; diagnostic, not acceptance |
| 43 | [`43_FVD_LAYOUT_STUDY.py`](../../43_FVD_LAYOUT_STUDY.py) | [Guide](FVD_LAYOUT_STUDY.md) | Compare FVD layouts (outrigger storey, CO/BT/CT brace sets, X/Y/both) with one common device set on two bases: rank by added damping from an elastic modal screen with the finite-K Maxwell cycle, then write inactive override files and a study file for NLTHA; research screen, not acceptance |
| 44 | [`44_COUPLED_WALL_CHECK.py`](../../44_COUPLED_WALL_CHECK.py) | [Guide](COUPLED_WALL_CHECK.md) | Shear walls with openings and coupling beams: pier forces at every floor cut, coupling-beam shear and chord rotation (shell lintels and TBI/Naish beam-hinge, compared), degree of coupling from NBC ESM, RSA design forces, Annex A 5.5.2(a) diagonal trigger and Naish rotation screen; elastic screen, not acceptance |
| 45 | [`45_MY_OWN_CHECKS.py`](../../45_MY_OWN_CHECKS.py) | [Guide](MY_OWN_CHECKS.md) | Run your own checks without an assistant: status of every saved NLTHA run, NBC 105 result table, wall crack-friction jump, wall solver comparison, brace check and the software tests; diagnostic, not acceptance |
| 46 | [`46_MAIN_NLTHA_RUN.py`](../../46_MAIN_NLTHA_RUN.py) | [Guide](MAIN_NLTHA_RUN.md) | Main nonlinear run of the final building, M0 to M6, in one form: run queue, members with bars, results, every check with its clause, interaction and joints, dampers and progress. Double-click `46 MAIN NLTHA RUN.cmd`. |
| 47 | [`47_NBC_CALCULATION_BOOK.py`](../../47_NBC_CALCULATION_BOOK.py) | [Guide](NBC_CALCULATION_BOOK.md) | Review published NLTHA evidence and inspect gravity, weight, periods, ESM and MRSM for M0–M6. |

The [workflow registry](../../components/shared/workflow_registry.py) owns the live numbering. See the [engineering dependency map](../review/00_CANONICAL_RUN_ORDER_AND_NAMING.md) and [repository audit](../../tools/audit_active_repository.py). Native engineering acceptance is separate.


## Modules 01–09 integrated navigation and local outputs

Start from Module 01: Import & audit exposes 02 readiness, 03 copy-only organizer and 04 audit; Gravity / NBC exposes 05 explicit ULS/SLS synchronization; Material laboratory exposes 06 parameter studies, 07 literature profiles, 08 published coupon calibration, and 09 measured FVD CSV fitting. The CLI actions run existing numbered scripts in isolated child processes, with a local log under diagnostics, not a second numerical implementation. No operation runs automatically. The selected export is normalized to its existing owner and incomplete imports are refused. Modules 06–09 now default to distinct semantic subdirectories under `09_SOFTWARE_DIAGNOSTICS/RUNS/MATERIAL_LAB/`; standalone material windows use the repository root when no export is selected. Existing reports and explicit output choices are preserved. Calibration requires fresh folders; no experiment/project acceptance or complete ETABS equivalence follows. Actual Windows GUI execution remains unverified.
