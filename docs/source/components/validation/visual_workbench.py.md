# visual_workbench.py — source documentation

**Python source:** [components/validation/visual_workbench.py](../../../../components/validation/visual_workbench.py)
**Git baseline content SHA:** d3f0a73c388f9159eafe3ef5d2f6ea7722283dbd
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-12-05 — Module 10 ordered reference metrics

Baseline: `d8dd432cea071cfa2c3d969e47a617f3e46a11a5`. Current launcher: `10_MATERIAL_DEVICE_VALIDATION.py`; owner: this module. Reviewed source at the pinned baseline: launcher, complete visual_workbench.py, visual_materials.py and expanded_workbench_tabs.py. Also inspected the program guide, project contracts, research register, component acceptance gates, related response-integrity and GUI-recovery tests, and workflow numbering. This is a focused review of the comparison boundary, not a complete semantic review of all transitive dependencies.

The measured-reference comparison requires nonempty, equal-length histories with finite step, x and y values. Step identifiers must match and increase strictly in file order, while cyclic displacement/strain x may reverse. For residuals d_i = y_sim,i - y_ref,i, RMSE = sqrt(sum(d_i^2)/N), with scaling by max(abs(d_i)) before squaring and math.fsum for the normalized sum. Zero scale returns zero. Nonfinite differences are rejected. The maximum absolute x difference and RMSE retain the original x and y units. The result remains METRICS_ONLY_NOT_VALIDATED; matching IDs are not evidence of matching units, protocol, specimen or measurement uncertainty. This is a software/numerical reduction, not a new constitutive parameter or design threshold.

Isolated local red/green replay of the copied pinned reference_metrics function and replacement: baseline 6 failures, 3 passes and 3 subtests passed; corrected 7 passes and 5 subtests passed. Regression file: `tests/test_visual_workbench_reference_metrics.py`. Includes duplicate/reversed steps, empty histories, finite large and tiny residuals, unrepresentable differences and a cyclic reversal. Full module import and full repository CI are not included in the isolated replay.

Synthetic 6,001-sample function-only benchmark, Python, 31 alternating timings: median baseline 0.003674 s; candidate 0.003061 s (~1.20x). Ordinary-case RMSE 2.9051923673117663 versus 2.905192367311766; absolute difference 4.44e-16. No native solver or whole-GUI speed claim; peak memory not measured.

Preserved: launcher, support/mesh classification, gravity and NBC mass contracts, solver settings, all material parameters, evidence statuses and archived source. Pending: full candidate CI, native Windows/Tk and OpenSees/XARA runs, experimental data and physical validation. Additional findings not changed: repeated CSV reads in the GUI comparison callback, missing/corrupt saved-run report handling, native process lifecycle and actual component/device qualification. No EDB or workbook identity was available or required for the synthetic reduction test.


### Follow-up: comparison snapshot (2026-12-05)
PR #452 merged as `394ae6ed9a52b2ed1cd79d2a6a8b14a4ef428ea8` after all six candidate workflows succeeded (headless pytest: 3,748 passed, 13 skipped, 213 warnings, 2,382 subtests passed). The follow-up uses one read per input CSV, reusing those parsed histories for metrics and overlay plots. This avoids disagreement if a file changes between metrics and plotting and eliminates two redundant reads for a successful comparison (four reads to two; no whole-GUI timing claim). It is not an atomic snapshot across two files; external edits during reading remain unsupported. The isolated copied callback red replay attempted a third read and failed; green replay checked two reads, plot arguments and written JSON using a controlled GUI boundary. The new repository regression exercises the actual callback and real comparison metric, with GUI and input-reader boundaries controlled. Full CI and native GUI verification are separate gates. Material, device, load, support and solver contracts are unchanged.


### Follow-up: saved report preflight (2026-12-05)
PR #453 merged as `817bc6b2c90109d74b16f8230cee27f4f91dac50` after six successful candidate workflows (3,749 tests passed, 13 skipped, 213 warnings, 2,382 subtests passed). The earlier PR #452 post-merge workflows also all succeeded (7/7). This patch checks the saved report's four expected cases, statuses, plot metadata and response file availability within the selected folder before clearing any old graphs. Legitimate FAILED cases remain failed and do not require response files. Missing or malformed reports retain previous graphs with an explicit status message; no status is upgraded. A copied callback-prefix replay reproduced JSONDecodeError and two KeyErrors, with graph destruction in the KeyError cases. Four isolated corrected-prefix/helper tests passed (five subtest cases plus valid/failed and missing-report scenarios); repository tests additionally exercise the actual callback. No native GUI test, full dependency review, atomic cross-file snapshot, CSV content validation during rendering or process-lifecycle correction is claimed. No material or solver settings changed.

### Follow-up: response CSV preflight (2026-12-05)

At baseline `77dc8042921fc813d41401aeb967fe6c281b0d65`, the workbench cleared each tab before decoding its response CSV. A header-only, malformed, or nonfinite BRB file could erase the previous graphs after earlier cases had already loaded. The shared figure builder now reads the plotted columns once and requires finite, nonempty data, including the BRB and linear FVD overlays. The workbench prepares every usable figure before replacing any graph, reports the failing filename and retains legitimate failed-case statuses.

The production callback regression reproduced three failures against baseline and passed afterward. Windows Python 3.12.14 and OpenSees 3.8.0 ran the Concrete01, Steel02, FVD and BRB numerical diagnostics before and after the change. All seven response CSVs and four plot PNGs matched byte for byte. The canonical workbench reached the Windows Tk event loop and exited on a timer. A multi-file snapshot and recovery from failures during Tk widget construction remain outside this check. These diagnostics establish component-level numerical evidence. Project materials, device qualification and building acceptance require source-matched data.
[Historical and current output paths](../../../../Material_Validation_Results_V149/README.md)

### Saved V150 diagnostics

For saved runs the wall plot lookup checks `04_FIGURES/Walls/wall_diagnostics.png` alongside `02_RESULTS` and falls back to `Walls/wall_diagnostics.png` within the selected results folder. The V150 audit publishes files in the managed layout. [V150 archive audit](../../tools/audit_material_validation_archive.py.md)
