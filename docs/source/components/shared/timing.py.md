# timing.py — source documentation

**Python source:** [components/shared/timing.py](../../../../components/shared/timing.py)
**Git baseline content SHA:** 5e321558283f2ff86caa37f97c841519a069db84
**Subsystem:** Solver, logging and response numerical utilities
**Priority:** P1 — verify with unit/integration tests

## Operation durations across modules

`operation_timing`, `OperationTimer`, and `timed_operation` append elapsed wall-clock time and outcome to the existing timing journal without walking output trees or generating artifact sidecars. The enclosing worker records a failed exit or cancellation when a solver cannot write its own journal. Artifact decorators continue to record output provenance.

The workbench writes one `09_SOFTWARE_DIAGNOSTICS/Operation_Timings.xlsx` workbook. It reads saved journals on request and skips archives, review copies, and linked aliases. **Ranking** groups processing spans by module and operation. **Operations** lists individual durations, outcomes, and source logs, with UI dispatch identified separately. Parent and child spans can overlap. Historical actions without a timing journal have no measured duration.

## Responsibilities and contracts
Part of the shared implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See subject-specific source citations. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-15 — canonical processing metadata (new runs only)

The old `timed_outputs` and `StageTimer` created `<artifact>.processing.json` beside every CSV/JSON/XLSX/PY result, proliferating hundreds of incidental root-level JSON files and cluttering user result folders. **New runs** retain original artifacts at their existing source paths for reader compatibility, but keep timing sidecars in `<selected-stage>/00_PROCESSING_METADATA/ARTIFACTS/<relative-subfolder>/<artifact>.processing.json`, with a single index and JSONL log inside `00_PROCESSING_METADATA/`. This is non-destructive: historical sidecars, original ETABS EDB/Excel, and solver outputs are never moved/deleted. Timing evidence cannot be mistaken for numerical analysis results. Nested metadata is filtered out on subsequent scans to prevent recursive sidecar generation.

This is a **specific writer correction**, not full migration of all legacy export-root sources. Complete root cleanup needs source reader migration, verified SHA manifests, rollback and native regression evidence. Source-only independent tests: `tests/test_timing_metadata_structure.py`; native dependent legacy tests adjusted: `tests/verify_v130.py`.

For explicit stages, `StageTimer` snapshots the size and modification time of immediate output files at startup. On finish it records newly created and observably modified files. Elapsed time uses a monotonic clock, and output selection works across wall-clock adjustments. Same-size rewrites with identical filesystem modification timestamps are indistinguishable from untouched files.


## 2026-11-17 short-run failure evidence correction

Prior timed_outputs used nanosecond wall clock and per-file mtime comparisons. Coarse filesystem timestamps could omit a new artifact and its failure-status sidecar. The wrapper now snapshots eligible files before and after each stage and records newly created or changed artifacts, excluding prior unchanged outputs. Failure exceptions propagate and processing sidecars live in 00_PROCESSING_METADATA/ARTIFACTS. Deterministic skew and existing stage tests: tests/test_timing_metadata_structure.py. This is timing metadata integrity, not native solver or engineering acceptance.


## 2026-12-01 — avoid recursive scans of excluded metadata

The timed stage snapshot prunes directories named exactly `00_PROCESSING_METADATA` or `__pycache__` before descent, at every depth. It continues to exclude legacy sidecars, index/log names, symbolic links and non-regular files. For remaining candidate files one non-following stat obtains the same size and nanosecond mtime. No change to artifact paths, sidecar schema, failure propagation, StageTimer's nonrecursive scope or numerical result content. The existing same-size/same-timestamp limitation remains. This is not a source SHA check.

Controlled filesystem benchmark (Linux Python 3.13.5, temporary synthetic tree, seven alternating elapsed samples, median): 25 story folders, 40 eligible CSV files each, two excluded nested directories per folder with 80 files each, 50 legacy sidecar/log files, file/directory/broken links and a FIFO. Exact ordered 1,000-entry snapshot agreement, including size and mtime. Legacy 95.527 ms, optimized 8.926 ms (10.70x, 90.66% less elapsed); observed Path.lstat calls 5,181 vs 1,003, excluded descendants 4,050 vs zero. Benchmark ran the extracted old function and proposed replacement locally; peak memory and Windows/production workflow timings were not measured. Speedup depends on tree composition. Deterministic tests in `tests/test_timing_metadata_structure.py` verify exclusion, changed-artifact semantics and symlinks; no timing threshold. Native structural equivalence is outside scope.

All three public symbols now have reference-tagged docstrings; remove only their resolved legacy exceptions. The canonical citation test remains unchanged.


## 2026-12-01 — sidecars skip fsync; the index stays durable

`_write_metadata` writes each `<artifact>.processing.json` with `atomic_json(..., durable=False)` and the cumulative `OUTPUT_TIMING_INDEX_V130.json` with the default durable write. Each sidecar record is exactly the record stored in the index under the artifact's relative path, so the fsynced index already carries every sidecar's content. Sidecar and index bytes are unchanged (verified against a golden capture of the whole `00_PROCESSING_METADATA` tree with a stubbed clock).

Limitation: after an OS crash or power loss a sidecar may be empty or stale. The index is still written durably (flush plus `os.fsync` of the file), but the parent directory is not fsynced, so after an OS crash the index may itself be the previous version. No tool regenerates a sidecar from the index. Temp-file plus `os.replace` still prevents readers seeing a partial sidecar. Tests: `tests/test_timing_metadata_structure.py`. Measured on a Linux sandbox only; Windows/NTFS cost was not measured. Timing metadata is not engineering acceptance.
