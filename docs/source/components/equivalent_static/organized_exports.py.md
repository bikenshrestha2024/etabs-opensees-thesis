# ESM combined inspection and non-destructive folder organizer

The combined exporter writes `ESM_Combined_Inspection.xlsx` and its manifest under `03_ESM/REVIEW_SNAPSHOTS/<UTC timestamp>_<unique suffix>`. It writes the ZIP with the same identifier to `03_ESM/07_EXPORT_ZIP`. The selected model folder supplies the evidence. A legacy selection can still supply files without becoming the ZIP destination. `LATEST_ESM_COMBINED_EXPORT.txt` links the review workbook, ZIP and manifest.

The publisher stages the workbook, manifest and expanded review under the review destination. It stages the ZIP under the upload destination and checks its CRC before publishing the pair. A failed ZIP write or publication leaves the previous review and locator available. [Shared output contract](../inputs/output_contract.py.md)

**Why:** The original six X/Y ESM scripts and per-case JSON, CSV, XLSX and PNG are scattered among unrelated gravity and seismic results. Earlier export controls were difficult to find and lacked one combined inspection workbook.

**When:** Export after computing ESM cases; this does NOT launch ETABS or OpenSees.

**Where:** components/equivalent_static/organized_exports.py and calculation_and_gui.py. Legacy producer and script paths remain unchanged.

**Who:** Research software maintainer validates Windows/UI and source fingerprint; qualified engineer independently validates structural response and code compliance.

**How:** Run python -m unittest discover -s tests -p test_esm_organized_export_gui.py -v. Every copied file has a SHA256/source-path record; no original results are moved, overwritten, renamed or deleted. Invalid JSON is marked INVALID SOURCE; absent calculations block the combined output.

**Source and acceptance status:** The user's ~95m high-rise ULS equivalent-static results remain COMPARISON ONLY under NBC 105:2025 §3.2.1. Vs30 evidence remains missing. Previous 6m-bay historical ETABS Aw-X=1.9582936 m² versus 12m grouped OpenSees Aw-X=2.0731745 m² is unresolved, not automatically reconciled. A linked Excel copy is not a solved native ETABS response.

**Engineering limitations:** A generated applied lateral Fi profile is not recovered story shear, drift or stiffness. Source EDB and model SHA identity plus actual ETABS cases/stories and dynamic basis are required before native ETABS comparison. For a true governing dynamic analysis use MRSM/NLTHA per applicable code and validated model.


## 2026-11-14 canonical shared layout and exact batch identity (mainline update)
The exporter calls `components.inputs.output_layout.review_snapshots_for(..., 'ESM')`, shared with gravity stage routing. It still creates immutable review **copies**, never moves active generated runners or edits the EDB. `Solver Batch Status` now includes individual solver cases, exit codes and elapsed seconds, the SHA256 of source `CASE_STATUS.json`, and lists of missing, duplicate and unexpected case identifiers. Completion requires an exact one-to-one match of the current generated runner script filenames with successful `CASE_STATUS` records (exit code 0); record count alone is no longer sufficient. A `COMPLETE_SOLVER_ONLY` label **never** means source-verified ETABS parity or NBC high-rise eligibility. Historical exports under `ESM_Organized` remain readable in their original location; only newly created snapshots use the canonical parent. The calculation JSON is not evidence that a corresponding solver case ran.

**Validation:** `python -m unittest tests.test_output_layout tests.test_organized_results tests.test_esm_organized_export_gui -v`. CI tests synthetic model/output metadata, not native structural response. User must restart the Windows launcher after updating `main`, then generate a new review ZIP; existing ZIPs will not be rewritten.


Relative `snapshot_path` values use forward slashes and match ZIP member names on both Windows and Linux.

**Pending batch identity gate.** A regenerated runner with the same filename can match a previously saved successful status row. Verify the SHA256 of each executed runner against the current script before using historical batch status as evidence of the current inputs. The status file SHA256 fingerprints the saved status, while executed-runner identity requires its own digest recorded at execution.


## ESM route identity and reviewed wall basis

Combined snapshots include the calculation comparison and ESM case-specific deformation, drift, irregularity and recorder-index sidecars. Legacy and route-prefixed runners for the same case are reconciled by the batch status.


## 2026-11-23 — Split legacy GUI path and canonical ESM case evidence

**Observed workflow:** ESM case calculations are written to the exact model/state
`03_ESM/RUNS/ULS/<case>` while a legacy selected GUI output remains under
`OpenSees_Analysis_Results/<case>`. Earlier `_exact_calculation_roots`
located JSON/CSV in the canonical sibling, but `_source_files` omitted the
canonical runner, plot, response CSV/Excel and recorder sidecars; likewise
`_latest_batch_status` compared legacy `CASE_STATUS.json` only with
legacy-local runners. This made valid canonical outputs disappear from a
combined ZIP or appear as missing solver cases.

**Correction:** Both the copy-only evidence enumerator and the
`COMPLETE_SOLVER_ONLY` process-status checker now take the exact
same-model, same-state calculation roots. No recursive search across other
model variants, states or older saved cases is introduced. The saved batch
still has to match every expected runner exactly, including duplicate,
missing and unexpected-case checks. Results are never inferred from a JSON
calculation or a zero solver exit alone. Historical source files are not moved.

**Regression:** `tests/test_esm_legacy_canonical_split.py` constructs
synthetic legacy and canonical roots, plus a same-level unrelated model,
checks all current-case artifacts in the combined manifest, and requires an
exact script/status match. Run alongside
`tests/test_esm_organized_export_gui.py` and
`tests/test_canonical_esm_output_routing.py`. This is a filesystem/software
correctness fix only; no native ETABS/OpenSees gravity, stiffness, mass,
source-wall or code compliance acceptance is implied.

**Outstanding:** Auto-generated seismic review ZIPs in the separate
`bundle_seismic_review` workflow need a source-aligned run-directory
manifest and an explicit distinction between pre-solver force packages and
post-solver response packages. A historical success row with an unchanged
runner filename still requires an executed-runner SHA256 before its solver
status is treated as belonging to newly generated inputs.

## 2026-11-23 — Recorded runner SHA and current-case batch identity

`_latest_batch_status(root, calculation_roots)` now requires every
`SUCCESS` / `return_code == 0` record to include a valid
`runner_sha256` and `runner_path`. The path must be a non-symlink exact-case
runner under the discovered legacy/canonical roots, and its current SHA256
must match the saved digest. A status from an older runner with an identical
filename, a historical row with no digest, or a path into an unrelated case
is marked `PARTIAL_OR_FAILED` with `runner_identity_issues`; source rows
remain visible and are not modified. This does not certify the native EDB,
model state, source workbook, numerical response or NBC compliance.

The `Solver Batch Status` worksheet now lists these identity issues
rather than only missing/duplicated case names. Regression:
`tests/test_esm_runner_sha_identity.py`, original
`test_esm_organized_export_gui.py`, and
`test_esm_legacy_canonical_split.py`. The producer records a digest
immediately before launching its child process, and compares with the
current script after a success before saving source evidence.

**Residual limitation:** the live source EDB, model input JSON and project
workbook can still change between runs; their own SHA/case manifests must be
validated independently. A file content digest before/after execution
is not an immutable process image and does not prove solver physics.


## 2026-11-23 — Reading canonical ESM comparison after legacy output relocation

For old saved ESM cases located in `OpenSees_Analysis_Results/<case>`, the combined reviewer may discover new comparison workbook/JSON pairs under the same project's `03_ESM/COMPARISONS`. It must check the current on-disk source EDB SHA-256 and require every compared case to be represented by the selected calculation JSON. If the EDB file, its identity or the matching case is unavailable, the comparison is excluded rather than imported by `latest` timestamp. Existing source and solver outputs are never moved. Synthetic tests: `tests/test_esm_comparison_stage_reader.py`. No ETABS/OpenSees engineering validation is implied.


## 2026-12-01 — reuse ESM review workbook styles

Create the same header font, fill and body alignment once per combined workbook. Preserve the full width scan, row values, original styles, filters, freeze panes, separate status-sheet construction and save/reload sequence. No change to calculation, model identity, source copying or acceptance status.

Combined ESM exports identify their revision using the selected source file hashes and saved batch status. Before reusing a revision, the exporter checks the expanded snapshot, the workbook and every archive member against its manifest. Identical files with the same destination are staged once. The manifest retains the source paths for each alias. A changed revision or invalid prior archive produces a fresh snapshot.

Actual local Linux CPython 3.13.5 / openpyxl 3.1.5 benchmark, manually copied original formatting loop and the proposed style reuse: one 5,001-row by 20-column sheet (header case, storey, value0..value17; data row i: ['ULS_X_E0', i%25] + [(i-j)*.000123456789012345 if j%5 else None for j in range(18)]) and a one-cell no-data sheet, 100,021 cells. Warm both loops once; five alternating repetitions on the preconstructed workbook. Median 1.265258901 s versus 0.800309056 s. Separate fresh 1,000-data-row workbook pairs had all six internal xl/ ZIP members byte-identical. Full ZIP metadata and peak memory not compared. Deterministic production helper regression in tests/test_esm_organized_export_gui.py compares internal XML with the old formatter. Raw timings in agent-edit record. Two public docstrings normalized; no legacy citation exceptions removed. Formatting-only benchmark, not full ESM export, native Windows or solver timing. Native acceptance NOT_VERIFIED.

## Combined workbook source binding

Case Summary and Storey Forces read the selected calculation copies after staging verifies their SHA-256 hashes and byte counts. Those same copies go into the ZIP. A source save after hashing causes the copy check to fail if the staged bytes differ, and the previous review and locator stay available. The manifest records `summary_input_basis: SHA256_VERIFIED_SNAPSHOT`. The first export after this change creates a new revision. Later exports can reuse that verified revision when the inputs match. Earlier packages stay readable. [ESM review](../../../../REVIEW_MAIN/02_ESM/REVIEW.md)
