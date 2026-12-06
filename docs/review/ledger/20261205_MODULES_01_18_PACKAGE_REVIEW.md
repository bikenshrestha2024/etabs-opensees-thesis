# Modules 01–18 package review, 5 December 2026

The review began at `77dc8042921fc813d41401aeb967fe6c281b0d65`. The package branch
incorporates Module 18 through [PR #466](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/466),
merged at `af46265583d54845c47682743b461e7b7eaecb56`. Launcher numbers follow the
[current index](../../programs/00_PROGRAM_INDEX.md). The old Stage 38 guide
describes the existing-model NLTHA workflow now launched by 31.

## Source review and corrections

All 18 numbered launcher sources were read in full. The table records additional
owner coverage and names the narrower sections where the owner was read in
part. It leaves the rest of each transitive dependency graph unassessed.

| Module | Execution path and reviewed source | Observed or corrected behavior |
|---|---|---|
| 01 | `01_MAIN_GUI.py` lines 1–140, V116 facade lines 1–8, startup and callback tests | The canonical parent captures a fresh child process log. A genuine Windows Tk instance entered the event loop with four root widgets and exited cleanly under a timed smoke harness. |
| 02 | `OpenSees_Workflow_V144.py` lines 1–504 | Invalid source JSON identifies the filename in the readiness diagnostic. Exercised snapshot and saved evidence export with synthetic data. |
| 03 | `components/inputs/export_mirror.py` lines 1–173, shared folder audit | Exercised the copy-only CLI. Originals and their checksums matched; the shared post-mirror audit recognizes destination conflicts. |
| 04 | `components/inputs/folder_audit.py` lines 1–346 | A directory in place of a mirror file, or a file in place of its parent directory, is flagged alongside the existing mirror conflicts. |
| 05 | `components/inputs/opensees_nbc_sync.py` lines 1–813 | A grouping template uses its captured EDB digest and refuses changes after capture. The optional ETABS geometry read detects a changed file and needs matching source digests for geometry comparison. Elevation differences already within the existing tolerance are checked over the shared extent. Synthetic workbook and JSON outputs and simulated COM tested. |
| 06 | `parameter_gui.py` lines 1–108 and `parameter_studies.py` lines 1–283 | Windows Tk startup and numerical parameter studies exercised. Existing material settings retained. |
| 07 | `material_catalog.py` lines 1–161 and parameter-study handoff | Windows Tk startup and eight canonical specimen-card numerical runs exercised. Each saved report leaves project transfer approval false. |
| 08 | `steel_calibration_gui.py` lines 1–69 and `Calibration_Steel02/01_CALIBRATE_STEEL02.py` lines 1–125 | Windows Tk startup and native published SimCenter coupon fit exercised. Training RMSE 26.2472 MPa and same-coupon held-out RMSE 32.2716 MPa. Independent specimen validation remains open. |
| 09 | `09_CALIBRATE_FVD_FROM_TEST.py` lines 1–406 and calibration destination reservation | The Module 10 launch action gives the CLI a fresh child directory and puts the process log beside it. An 81-sample synthetic calibration completed. |
| 10 | `visual_workbench.py` and `visual_materials.py` lines 1–207 each, `expanded_workbench_tabs.py` lines 1–50 and 208–261 | Reads and validates saved response columns before replacing any graphs. Invalid CSVs leave the current figures visible. Fixed the measured-FVD GUI handoff. |
| 11 | `11_NATIVE_DEVICE_BENCHMARK.py` lines 1–362 | A failed native increment retains the preceding finite rows as a partial history. A requested duration must align with the uniform time step. The two native 1,000-row successful histories matched baseline bytes. |
| 12 | `wall_validation.py` lines 1–220 and wall validation GUI lines 1–72 | Missing or malformed published curve data leaves the numerical diagnostic and its saved plot available, with an explicit overlay status. Short E-SFI and Lu histories matched baseline bytes. The full Lu cyclic route still failed in both revisions. |
| 13 | `library_excel.py` lines 1–195, mapping facade lines 1–8, `mapping_audit.py` lines 1–164 | Windows uses a same-directory non-replacing rename after serialization. Nonfinite numeric inputs fail before publication. Reopened the CLI's four workbook sections and provenance sheet and checked the source digest. |
| 14 | `research_results_gui.py` lines 1–132 and batch driver lines 1–35 | A saved report must name the requested model and declare a completed study status before displaying it as completed. Eight numerical reports were exercised through the canonical runner. |
| 15 | V137 facades lines 1–3 each, `literature_demo_gui.py` lines 1–125, `literature_demo.py` lines 1–174 | Verifies native time advancement and finite responses before publishing a completed demonstration. Clears the isolated domain on failure. Both 31.16 s El Centro teaching histories matched baseline bytes. |
| 16 | `16_AUDIT_LOAD_CONNECTIONS.py` lines 1–79 | Refuses duplicate JSON keys and conflicting aliases in the node and support catalogs. Mixed integer and string element references still resolve to one unambiguous node. |
| 17 | `17_GRAVITY.py` lines 1–19, gravity facade lines 1–8, `output_ownership.py` lines 1–160 | Checks Windows directory junctions before resolving index paths. Regular canonical precedence and legacy file discovery were verified. |
| 18 | `18_MODAL_ULS_SLS.py` lines 1–19, modal facade lines 1–8, `analysis.py` lines 202–595, `gui_and_reports.py` lines 1–91 and 477–674 | PR #466 rejects unequal eigenvalue and period sequences and nonfinite six-DOF ordinates before publishing a mode-shape CSV. Old complete output survives failure. |

## Executed verification

Windows used conda-forge Python 3.12.14, OpenSees 3.8.0, openpyxl 3.1.5
and NumPy 2.5.3. Local models, fixture results and workbooks stayed outside the
tracked package.

| Check | Result | Applicable evidence |
|---|---|---|
| Modules 01, 16 and 17 | 21 passed, 3 skipped for startup and navigation; 41 passed, 3 skipped in the initial connectivity and gravity check | Saved startup logs, read-only CLI output, existing index and case registries. An actual NTFS junction in a scratch directory was refused before the gravity index could be written. |
| Modules 02–05 | 104 passed, 14 skipped, 6 subtests passed | Six regressions reproduced before the owner fixes. Synthetic CLI and snapshot tests passed. |
| Modules 06–10 | 77 passed, 3 skipped, 153 subtests passed | Saved response and FVD launch failures reproduced before the fixes. All seven diagnostic CSVs and four PNGs matched baseline hashes. |
| Modules 11–15 | 90 passed, 2 skipped, 13 subtests passed | Native device, short wall, Excel, component batch and full teaching-portal runs. |
| Module 18 exact PR head | 22 Windows tests and 9 subtests passed; 7/7 GitHub workflows passed | Two native oscillator eigenvalues 25 and 64 s⁻², periods 1.2566370614359172 and 0.7853981633974483 s, and 100% participation for both fixture translation axes. |
| Combined Windows suite for affected paths | 251 passed, 22 skipped, 343 subtests passed | Includes reviewer-found regressions for a replaced EDB, linked calibration directory, malformed response rows, native exceptions, duplicate JSON keys and nonfinite nested workbook values. |
| Broad Windows baseline | 3,750 passed, 79 skipped, 42 failures or subfailures, 2,357 subtests passed | Includes Git subprocess and history availability failures, checkout byte hashes, Windows path-case assertions and Module 13 hardlink publication. These baseline counts precede the package fixes. |

The native oscillator solves each uncoupled direction using `λ = k/m` and
`T = 2π/√λ`. Period comparisons used relative tolerance 1e-12 for that
two-degree-of-freedom fixture. [OpenSees eigen command](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/eigen.html)

Full gravity retains 1.0D + 1.0L including applicable assigned roof live.
The separate seismic weight follows category participation in NBC 105:2025
§5.2 Table 5-1. The primary model retains 32 physical foundations and 44
wall-mesh transfer points. [Project physical contract](../../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md) ·
[Issued NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

| Same-input check | Measured result | Scope |
|---|---|---|
| Module 16 on a saved assembly | Seven paired full reports matched exactly. Median 324.462 ms baseline and 398.527 ms candidate. | Includes reading and parsing the model JSON. Detecting entries the default parser would discard took about 23% more time in this replay. |
| Modules 11, 12 and 15 response parity | Device histories, 10-row E-SFI and 41-row Lu short diagnostics, and both 12,465-row teaching-portal histories were byte-identical. | Evidence integrity and isolated native runs. No building solver benchmark. |
| Module 12 full Lu cyclic protocol | Both baseline and candidate terminated with native code -3 after 1,000 equilibrium iterations at the failed increment. The 796 saved rows matched; last recorded displacement was about -0.050 mm. | Full specimen numerical convergence remains open. |

## Remaining package acceptance

| Item | Status | Required evidence |
|---|---|---|
| Modules 01–05 source conversion and input identity | Software paths verified within the listed scope | Bind one private EDB, source workbook and exported assembly. Check native force paths, workbook formula values and same-source ETABS readback before adopting the input set. |
| Modules 06–15 materials and devices | Numerical diagnostics and evidence checks verified within the listed scope | Obtain independent experimental cycles and project calibration inputs. Reproduce the full Lu cyclic history and qualify FVD/BRB, wall confinement and building material selections. |
| Module 16 physical load transfer and Module 17 local reactions | Blocked for engineering acceptance | Recover same-source shell edge/MPC force transfer and compare 32-joint reactions and common physical cuts. The rebuilt elastic case still has a 768.045 kN pointwise residual. [Issue #140](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/140) |
| Module 18 building modal validation | Diagnostic software verified within scope | Run independent source-matched ULS and SLS cases. Compare mass operator, periods and shapes against ETABS and verify the actual directional mode coverage. |
| Remaining engineering and package backlog | Open | Use the [Windows native run sheet](../../validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md) for full-record and M0–M6 checks. Case migration, ESM completeness, source and solver separation, and function-level semantic review have separate acceptance criteria. [Issues #177](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/177) · [#174](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/174) · [#186](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/186) · [#142](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/142) · [#75](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/75) |

Editor: OpenAI Codex desktop. Exact inference model identifier unavailable.
