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

The standalone GUI and CLI share a managed `WALL_VALIDATION` case and a child process that captures native stdout and stderr. The worker claims the case before starting. The parent records a premature exit when the child has left a created or running manifest. A failed route remains in `02_RESULTS/wall_validation.json` alongside successful route results. Figures go to `04_FIGURES`. Direct `run(out, ...)` and CLI `--output` retain the flat layout. [Wall diagnostics output](../../../programs/07_WALL_VALIDATION.md#managed-wall-diagnostics)

A failed route is identified in the figure title. A saved partial curve shows its sample count in the legend. If the solver produced no numerical history, the panel says so, and the Lu reference remains labelled as the published test when available. A route omitted from the run has its axes hidden and displays `Not run`. [Historical Lu audit](../../tools/audit_lu_wall_archive.py.md)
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


### Follow-up — last permitted Lu increment (2026-12-05)

PR #456 merged as `554265ae492a109bc8a885100e1e40c7dae3b365` after six candidate workflows succeeded (3,752 tests passed, 13 skipped, 213 warnings, 2,382 subtests passed; pytest 153.39 s). The complete current Lu implementation was reopened at the merged commit (blob fdb05d595e0e450f58db11bf504fa7bfc37940e3). The original inner for/else raised a target-limit failure even if its 10,000th successful increment reached the target. Check the last accepted finite recorded displacement against the existing strict abs(target-u)<1e-10 m criterion before failing at exhaustion. Preserve the 10,000-increment cap, 1e-5 m increment limit, applied loads, commands, target sequence, acceptance tolerance, prior partial CSV retention and experimental NOT_ACCEPTED status. No additional native response query or numerical solve is introduced. Isolated local replay of the exact copied loop using a deterministic mock displacement API and stub CSV writer: red 2 failed/2 passed, green 4 passed, Python compilation passed. Cases: +0.1 m and -0.1 m targets reached at the exact bound; +0.10002 m still fails and retains 10,001 rows including initial state; +0.0001 m succeeds in 10 steps. The added repository regression exercises the actual Lu function with mock native API and real CSV writer; candidate CI pending. Synthetic boundary targets are not the published specimen loading protocol. No native solver timing, convergence, model-equivalence or experimental qualification claim. Native exception cleanup and plot recovery remain separate open issues. Project geometry, confinement, 32 physical supports/44 transfer points and gravity/seismic weight contracts are unaffected. Historical outputs are retained.

### Lu reference overlay recovery

The optional plot overlay reads the published displacement (mm) and force (kN) columns. The wall report records the exact SHA-256 when at least two finite pairs can be plotted. Missing, malformed, or nonfinite reference data are reported as `UNAVAILABLE` and identified on the diagnostic plot. The numerical diagnostic history and its status remain available.

Windows OpenSeesPy 3.8.0 reproduced byte-identical short E-SFI (10 rows) and Lu (41 rows) histories against main `77dc8042921fc813d41401aeb967fe6c281b0d65`. The full Lu protocol (SHA-256 `b8b41aeff2a2614f89594685bd3b94af4f6add7d233310ab694109941b04b0ae`) failed on both versions with native return `-3` after the 1,000-iteration limit. Both retained the same 796 finite rows and last recorded displacement of −0.050 mm. Full cyclic convergence, protocol and sign alignment, and independent specimen acceptance remain open.


### Lu specimen manifest checks

The workbench validates the model and, for full cyclic runs, the prescribed
displacement file against the [specimen manifest](../../../../wall_validation_sources/SOURCE_MANIFEST.json)
before issuing OpenSees commands. It reads both from the same manifest snapshot.
The visual overlay checks its own input and records an unavailable reference if
its data fail verification or its manifest differs from the completed route.\nOutput filenames and existing raw-byte
fingerprints are stable. A completed Lu route and a usable overlay also report
the SHA-256 of the manifest bytes they checked. The source folder guide explains
how the pinned upstream and checkout hashes relate to the legacy digest.
[Source folder guide](../../../../wall_validation_sources/README.md)
