# wall_validation.py — source documentation

**Python source:** [components/validation/wall_validation.py](../../../../components/validation/wall_validation.py)
**Git baseline content SHA:** 2b33e21b10f5fb525b821fbac163e0814794cbe1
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

## 2026-11-29 — output isolation

Each standalone GUI/default CLI attempt receives a fresh `Wall_Validation_Results/RUNS/Run_*` directory. Explicit `--output` and the combined materials workbench retain their specified directory contract, but wall validation now rejects an existing report, plot, history, matrix or previous attempt marker before calling a route. The exclusive marker prevents concurrent wall runs sharing an output directory. A preopened GUI log is permitted. Historical reports remain unchanged, and the GUI labels historical and current-run evidence separately. No route algorithms, material parameters, units, or structural assumptions change. Individual failed routes remain visible in the JSON; the process exit code is not proof of route success. Tests use stubbed native routes only; actual specimen and full-building qualification remain open.

## 2026-12-04 — finite response and truthful run status

Check native gravity reaction and each recorded displacement/shear for finiteness; preserve previously accepted finite rows on nonfinite samples and failed increments. Lu protocol must be nonempty and finite; preserve rows when its iteration bound is exhausted. No solver step, tolerance, units, geometry or material parameters change. Distinguish `COMPLETED_NUMERICAL_ONLY` from `FAILED_OR_PARTIAL`; no axial-equilibrium measurement claim when none exists. Standalone CLI exits nonzero for failed routes, while the combined materials caller still receives the report. Use canonical strict atomic JSON for the run report, preserve comparison input bytes and existing comparisons, reject linked output directories using the shared guard. E-SFI-only diagnostics no longer read the unrelated Lu plot reference. GUI log reads limited to 24,000 bytes; prevent closing the standalone window while its worker is active (parent-window shutdown remains outside this guard). No native timing measurement, experimental reproduction, source-paper full-text verification or full-building validation. Tests: `tests/test_wall_validation_run_isolation.py`.


## 2026-12-05 — Module 12 Lu source and protocol identity

Pinned main `817bc6b2c90109d74b16f8230cee27f4f91dac50`; inspected complete launcher `12_WALL_VALIDATION.py` (blob f874f85276c4203f37cecf572fcb774cf8b5e1e0), GUI owner `OpenSees_Wall_Validation_V147.py` (ff3351907b6abbc87d8af66d246a63b8586811cf), complete wall_validation.py (0c7b08c0acd939228b7d284f3f88c4579278ceb9), isolation regression tests, SFI worker, program and source guides, source manifest and direct caller search. No claim of full transitive inspection. The Lu 2015 route (DOI 10.1016/j.finel.2015.01.006) now hashes the exact raw model bytes decoded for AST parsing rather than reopening the file after the run. It records the SHA-256 of the full prescribed-displacement protocol bytes decoded into targets, or null for the built-in short protocol. Existing source_sha256 field and output names are preserved; protocol_sha256 is additive. UTF-8 BOM and CRLF bytes remain part of the fingerprint, while decoded input semantics remain unchanged. One model-file read is eliminated on successful runs (two to one); no timing or memory speedup claim. No source manifest enforcement or authentication is implied by these digests. Concurrent input changes during an individual read remain unsupported; trusted source files only.

Isolated local Python 3.13.5 replay of the copied complete Lu function with mock native API and stubbed CSV writer: RED 2 failed/1 passed; GREEN 3 passed; copied source and tests compiled. Repository regression added to tests/test_wall_validation_run_isolation.py uses actual module and CSV writer; full CI pending. The original-source mutation scenario verifies the recorded digest against the original parsed bytes. No solver commands, target values, gravity loading, material, stiffness, geometry, force conversion (N to kN) or convergence tolerances changed. EDB/workbook identity not applicable to isolated specimen diagnostics, unavailable for project verification. No native OpenSeesPy/XARA in local runtime; local Git DNS lookup failed. G05 wall experimental reproduction, full Lu cyclic convergence, source-manifest cross-check, confined boundary mapping and building transfer remain unverified. Other open source findings: the Lu plotting reference can fail after report persistence; native exception cleanup and exact last-step target handling require separate tests. SOURCE_CHECKED (focused scope); NUMERICALLY_CONVERGED, ETABS_OPENSEES_MATCHED, EXPERIMENT_VALIDATED, CODE_ACCEPTED: NOT_VERIFIED for this patch.
