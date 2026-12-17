# Uniform analysis-output contract — ETABS ↔ OpenSeesPy

**Source:** `components/inputs/output_contract.py`; central resolver `components/inputs/output_layout.py`. This is filesystem provenance and software UI policy, **not** NBC 105:2025 structural certification.

## Canonical stage ownership

All new stage tools should call `canonical_stage_folder(stage)` / `create_case_run(...)` instead of constructing stage names locally:

| Stage key | Folder |
|---|---|
| ETABS_EXPORT | `01_ETABS_EXPORT` |
| GRAVITY | `02_GRAVITY` |
| ESM | `03_ESM` |
| MODAL | `04_MODAL` |
| MRSM | `05_MRSM` |
| LTHA | `06_LINEAR_TIME_HISTORY` |
| NLTHA | `07_NONLINEAR_TIME_HISTORY` |

Auxiliary destinations remain distinct: `02_MODEL` (MESH_04/08/16 model assembly), `08_ETABS_COMPARISONS`, `09_SOFTWARE_DIAGNOSTICS`, `90_UPLOAD_PACKAGES`. The old `06_LINEAR_TH` and `07_NONLINEAR_TH` directories are **readable aliases**, never new production stage directories. `OpenSees_Analysis_Results` is retained for historical runs. No existing file has been moved.

`refuse_source_overwrite(destination, sources)` rejects a derived-output filename that resolves to an input or refers to the same existing file through a hard link. Call it for every intended output before creating files.

Manifest inspection returns the assembled-model SHA from the same validated read as the solver status. The presence of a source-script fingerprint is reported separately.

## Case run layout

Modal, MRSM and both history modules use `RUNS/<STATE>/<UTC-ID>` for new runs. Their manifests retain the full case identity and record `STATE_RUN`. Readers also accept the earlier `CASE_RUN` layout below. Modal publishes evidence directly under its stage's `07_EXPORT_ZIP`. Other modules retain case-level exports where required by their readers.

```text
<export>/<STAGE>/RUNS/<STATE>/<CASE_ID>/<UTC_TIMESTAMP_RANDOM>/
├── 00_INPUT_SOURCE/
│   └── CASE_MANIFEST.json
├── 01_LOGS/
├── 02_RESULTS/
├── 03_EXCEL/
├── 04_FIGURES/
├── 05_COMPARISONS/
├── 06_REVIEW/
└── 07_EXPORT_ZIP/
```

This layout is **available as a shared API**, not automatically applied to all historic/active stage runners. Each stage's writer+reader must be connected and Windows-tested before switching its production path. Never use folder existence alone as run-completion evidence.

## API contract

- `create_case_run(export_dir, stage, case_id, state='AS_CONFIGURED', model_sha256=None, source_edb_sha256=None, units='kN-m-s')` creates a **new** unique run only. Validates safe path components and the explicitly supplied kN–m–s or kN–mm–s model basis. The history modules use the model's declared length basis; result output units (e.g., exported metres) must still be verified separately. Hash fields are explicit, not inferred.
- `prepare_history_run(model_script, stage, state, scope, model_length_unit=...)` creates distinct source-script-fingerprinted LTHA/NLTHA runs in the matching stage and stores the units (`m` or `mm`) explicitly. The script SHA is **not** an assembled model SHA, and a truncated transient never becomes a full-record PASS.
- `publish_history_workbook(workbook, results, stage=..., filename=...)` resolves either history runner’s `02_RESULTS` against its case manifest, publishes to `03_EXCEL` for a canonical run, and returns the verified file’s SHA-256. A flat export saves to the selected results directory.
- `stage_history_figures(results, stage=..., filenames=...)` resolves the same manifest and yields a temporary rendering directory for the selected case. It validates the staged figures before replacing them in `04_FIGURES` or the flat results directory. Each replacement is atomic.
- `copy_history_presentation(run, results, log, complete, exclude_names=())` copies the history log and optional presentation files. The history runners exclude their standard workbook. LTHA also excludes the two figures it renders directly in `04_FIGURES`.
- `inspect_case_manifest(run_dir, expected_stage=...)` reads a case without modification and verifies source/state identity, declared model units, standard subfolders, recorded SHA syntax and status vocabulary. It also requires that the canonical stage recorded inside the manifest matches the physical containing stage directory, even when `expected_stage` is omitted; a missing, unknown, or alias-only recorded stage is not a valid canonical manifest. Any discrepancy is listed as an issue, **not silently repaired**.
- `iter_stage_case_runs(stage_dir)` yields run paths and linked-path findings for the two contract depths. Both project audits inspect those paths through `inspect_case_manifest`. Direct manifest evidence identifies a compact candidate even when its directory name is invalid. A correctly named compact run with a missing manifest is still reported. A case label that matches the compact run-ID pattern remains readable when it contains historical run evidence.
- `record_case_status(run_dir, 'RUNNING'|'COMPLETED_SOLVER_ONLY'|'FAILED'|'INTERRUPTED'|'INCOMPLETE')` updates the manifest without making any design-acceptance assertion. `VERIFIED_ETABS_EQUIVALENCE` cannot be set without a separate engineering-review field and is not self-certifying.
- `style_workbook(workbook)` applies common navy headers, white bold text, alternating row shading, fixed 30-point header height, freeze/filter and bounded column widths to a new generated Excel workbook, without modifying cell values. Applied to V142 review Excel; other module workbooks require individually verified integration.
- `atomic_json(path, data)` writes UTF-8 with sorted keys and two-space indentation. It rejects nonfinite numbers and replaces the destination atomically. A Windows reader can briefly prevent replacement. The writer retries Windows access, sharing and lock errors for up to 1.57 seconds of backoff, checking any requested destination digest before every replacement. Other errors propagate. Use `ensure_ascii=True` when a report must escape filesystem names containing undecodable bytes.
- `exclusive_output_lock(path, purpose=...)` coordinates writers sharing one checked local output path. It releases the lock on exit or process termination and retains the lock file for subsequent writers. This lock protects participating writers that use the same file.
- `stage_new_report_bundle(destination, filenames, staging_filenames=None)` validates distinct portable report names, rejects existing or linked targets, and yields the absolute output and staging directories. Portable report basenames may be up to 255 ASCII characters. A short private directory prefix and optional compact staging filenames reduce the path length needed during publication. Render the entire bundle into staging and list the index last. On a successful exit, each file publishes without replacement. A rendering error publishes no files. A publication error can leave already published companions, so readers should wait for the index and retries should use a fresh bundle. This helper is intended for derived reports on ordinary local filesystems.
- `stage_new_review_bundle(snapshot, archive)` provides the single-ZIP interface. `stage_new_review_archives(snapshot, archive_directory, filenames)` stages an expanded folder and related ZIPs near their final directories using short names. It yields the staged folder and a map of final ZIP names to staged paths. The caller writes and verifies all derived artifacts before exiting the context. Exclusive publication follows the supplied order. If publication fails, the helper moves the new snapshot back into staging for cleanup. Update locators after the context exits successfully.
- `inspect_case_manifest(...)` provides `manifest_sha256` when it can parse the manifest. The digest covers the exact bytes it inspected so publishers can verify the archive contains the same completion record.
- `modal_run_requires_manifest(run_dir)` recognizes compact Modal runs even if their manifest is missing. It also recognizes manifest-backed runs under the Modal stage so the archive and saved-result readers use the same completion gate.
- `write_table(path, rows, columns=...)` writes deterministic nonblank string headers, CSV comma-delimited, UTF-8, stable \n line endings, atomic replacement. Real floating scalars (including NumPy float32/float64 when available) and `Decimal` NaN/Infinity values are rejected before publication; a rejected file leaves no partial CSV. Authors remain responsible for units, signs, complete case identification and validating numeric values that arrive as strings or other third-party scalar types.
- `result_roots(path, stages=(...), include_legacy=True)` returns only existing canonical/historical results roots, deduplicates parent-child paths and never makes analysis files.
- `create_project_layout()` now obtains canonical stage folders from that same registry. Legacy stage strings passed to `case_folder()` are resolved to canonical destinations. Existing historical folders retain their prior names.

## Output formatting expectations for GUIs/ZIP publishers

Every future figure/report should share:
- consistent title `<STATE> | <METHOD> | <CASE_ID> | <MODEL_ID>`, units on **every** ordinate/abscissa, explicit global/local axes and sign convention;
- a common statuses vocabulary: missing, running, solver-only completed, failed, incomplete, source-equivalence unverified, reviewed/accepted;
- input evidence: source EDB SHA, assembled model SHA, loads, mass and unit conventions, support choice, stiffness state, record/direction and orientation, numerical solver settings, duration/step and convergence;
- CSV/Excel sorted by natural story elevation then element/native ID, numeric cells for physical quantities, metadata and actual source references in independent tabs;
- ZIPs grouped into `00_INPUT_SOURCE`, `01_LOGS`, `02_RESULTS`, `03_EXCEL`, `04_FIGURES`, `05_COMPARISONS`, `06_REVIEW`; a manifest of source SHA and files, with failed/missing evidence explicit. Exclude ETABS original EDB, source calculations and confidential project datasets unless user expressly approves.

**Engineering safeguards:** the 32/76/97-node support cases are distinct; do not change physical restraints to repair a report path. The project-adopted IS 16700:2023 slab stiffness remains 0.25 Ig ULS / 0.35 Ig SLS, without forcing OpenSees shell parameter values; actual section commands must be audited. Do not label a zero-length/blank drift graph as a valid zero response. Native ETABS/OpenSees and NLTHA calibration remain separate validation gates.

## Common local project-wide stage inventory

`python tools/audit_stage_output_migration.py "<selected export case>" --write` now publishes two **new** time-stamped diagnostics under `09_SOFTWARE_DIAGNOSTICS/MIGRATION_AUDITS`:

- `Live_Stage_Output_Audit_<UTC>.json` — uniform seven-stage and auxiliary directory inventory, case manifest statuses, source/units evidence, invalid folder contract counts and pending native checks.
- `Live_Stage_Output_Audit_<UTC>.xlsx` — five consistently styled tabs: Stage summary, Case registry, Missing or inconsistent, Auxiliary folders and Read first. The workbook contains navigation metadata and review flags rather than confidential EDB contents or numerical design approval.

For a managed audit, pass `--write --output-root <existing-output-owner>`. The shared case creator places the JSON in `02_RESULTS` and the workbook in `03_EXCEL`. The manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN` once both reports exist. `Saved_Project_V156` requires a separate output owner and is protected from new writes through `create_case_run`. [Saved-project audit](../../../validation/20261208_SAVED_PROJECT_V156_OUTPUT_REVIEW.md)

Without `--write`, the audit is read-only and prints summary status. It does not rearrange or delete files. Existing original EDB/Excel outputs remain unchanged, and users should **not commit local audit files** with absolute project paths.

The case creator also refuses resolved output owners inside the repository's `archive/`. A project directory named `archive` elsewhere can still own a standard managed run. [Repository archive index](../../../../archive/README.md)

## Migration acceptance

1. Locate each writer, GUI field, auto-open, PDF/Excel exporter, ZIP publisher and reader, then change them together in one stage-specific PR.
2. Run `tests/test_unified_output_contract.py`, existing folder tests, `tests/test_project_output_layout_v171.py`, and a native Windows smoke case.
3. Verify that old results still open, new exact stage outputs are discovered once, source hash/case is preserved, output status is truthful and no original model/workbook was modified.
4. Record stage-specific acceptance or blocker under `REVIEW_MAIN`. **Do not mass-migrate numerical output names or rename solver native IDs.**

## V22 migration inventory: missing runs and linked diagnostics

The read-only stage audit now reports `MISSING_CASE_MANIFEST` when a canonical `RUNS/<state>/<case>/<run-id>` directory exists without `00_INPUT_SOURCE/CASE_MANIFEST.json`. It flags linked intermediate state/case/run paths without descending through them. Each JSON stage entry and workbook Stage summary include `missing_run_manifest_count` and `linked_run_path_count` separately from total manifest count; the detailed Missing or inconsistent sheet gives exact affected paths. The explicit `--write` publisher refuses linked `09_SOFTWARE_DIAGNOSTICS`, `MIGRATION_AUDITS` and `RUNS` destinations before creating its JSON/Excel report. These checks only inventory filesystem evidence; they do **not** infer that a solver ran or migrate old writers. Regression: `tests/test_stage_output_migration_audit.py`.

## V27 — fail-closed identifiers and linked destinations (2026-11-15)

`safe_component()` now rejects missing/boolean run identifiers, instead of converting them into `None`/`True`/`False` literal directory names. `inspect_case_manifest()` now requires exact string identity of `case_id`, `state`, and `run_id`, rejecting surrounding whitespace or missing values even when a stripped value would be syntactically safe. This is a provenance and identity check; it does not change historic case names or move old results.

`atomic_json()` and `write_table()` now check for pre-existing symlinks in the entire target path ancestor chain and at the final file name. The validation runs before creating any directories, after creating the parent, and before `os.replace`; the output remains atomic for ordinary local filesystem writes. As with ordinary `Path.is_symlink()` checks, OS-level concurrent directory swaps/junction semantics are not fully solved; do not treat this as a multi-user adversarial filesystem security boundary. The change preserves the source JSON/CSV content and filenames, and does not write to source EDB/Excel.

Regression: `tests/test_unified_output_contract.py`. This is software validation only, not an ETABS/OpenSees physics acceptance gate.

## V28 — status publication requires matching canonical identity (2026-11-15)

`record_case_status()` now obtains a read-only `inspect_case_manifest(run_dir)` result and **refuses every invalid or misfiled manifest** before changing `solver_status`. A valid schema string alone is insufficient: stage/state/case/run path identity, declared units, SHA syntax, enumerated subfolders and status constraints are checked together. The inspector also reports `LINKED_CASE_MANIFEST_PATH` when the run root, `00_INPUT_SOURCE` directory or manifest file is a direct symlink; it does not rewrite old results. Existing valid new-run transitions remain compatible. This gate does **not** independently verify the ETABS EDB, physical load path, native solver completion or engineering certification.

For managed Stage 38 folders, `PREFLIGHT_ONLY_NO_SOLVER_RUN` identifies a published input check and `EXPLORATORY_TRUNCATED_TRIAL_ONLY` identifies a published diagnostic with verified XY and YX histories. Full exploratory records keep `COMPLETED_SOLVER_ONLY`. Inspect the detailed Stage 38 status for the history and source evidence. All three folder states carry `NOT_VERIFIED` structural acceptance.

Regression: `tests/test_unified_output_contract.py` tests mismatched stage/case/run/units, linked source manifest and unchanged original JSON on refusal.


## 2026-11-15 manifest symlink ancestry safeguard

The read-only `inspect_case_manifest` function now checks the **unresolved** run directory and every parent for symlinks before resolving paths. Previously, resolving a run path could hide a symlinked stage or case ancestor, allowing a redirected manifest to appear valid. A detected linked parent returns `LINKED_CASE_MANIFEST_PATH` without reading the redirected manifest. The same check protects `record_case_status`, which depends on the inspection gate. A synthetic local symlink regression test verifies non-mutation. This does not eliminate concurrent filesystem races or validate physical ETABS/OpenSees analysis.


## Linked input-source evidence visibility (2026-11-15)

`tools/audit_stage_output_migration.py` checks every canonical `RUNS/<state>/<case>/<run>/00_INPUT_SOURCE/CASE_MANIFEST.json` location without following links. A symlinked `00_INPUT_SOURCE` directory is inventoried as `SYMLINKED_RUN_INPUT_SOURCE_REFUSED`; a symlinked manifest is reported as `SYMLINKED_RUN_MANIFEST_REFUSED`. Previously the depth walk could silently treat these files as present while the `rglob` step skipped them, producing an inaccurate zero-issue output. Both are excluded from run counts, included in linked-path totals, and do not count as solver evidence. Deterministic filesystem-only tests cover the cases. No user ETABS file or structural result is migrated by this audit.

Manifest inspection reports INVALID_SOLVER_STATUS and returns UNKNOWN for malformed or unrecognized solver status values, including JSON arrays and objects.


## 2026-11-23 — Compact, source-hashed new history case directories

The optional shared `compact_case_id(stage, scope, source_sha256)` produces a
Windows-portable **48-character-or-shorter** identifier using a shortened stage,
a sanitized, truncated human scope, a six-hex full-scope disambiguator and 12
hex characters of the verified source SHA256. It fails for missing/invalid SHA,
unsupported stages or invalid lengths. The full original model script filename,
complete 64-character source SHA, analysis state, units, and acceptance status
remain in `HISTORY_INPUT_PROVENANCE.json` and `CASE_MANIFEST.json`. This
helper is opt-in for later module writer+reader migrations; `prepare_history_run`
now uses it for **new LTHA and NLTHA** runs only. Existing long folders are
never moved or renamed. Filename/12-hex ID alone is not engineering/model
acceptance: downstream readers must check the full manifest and source SHA.
Synthetic tests: `tests/test_history_run_output_contract.py`.


## 2026-11-24 — Source-bound shortening for **new manifested run folders**

The existing `compact_case_id(stage, scope, sha256)` is now recognized for every canonical/auxiliary stage in `ALL_STAGE_FOLDERS`, including MODEL, ETABS_COMPARISONS, SOFTWARE_DIAGNOSTICS and UPLOAD_PACKAGES. No stage directory itself is renamed. When `create_case_run` is given a valid portable human case label **longer than 48 characters** and a complete 64-hex `model_sha256` or `source_edb_sha256`, it produces the established max-48-character stage/scope-token/source-token name. The full original input remains in `00_INPUT_SOURCE/CASE_MANIFEST.json` as `original_case_id`, along with `case_label_mode=COMPACT_SOURCE_BOUND` and `compact_source_basis` (MODEL_SHA256 preferred over SOURCE_EDB_SHA256). The manifest reader exposes the validated full name as `case_label` for the converter and both Studio Results viewers. `case_id` remains the folder identifier used to resolve files. Older manifests display their existing case IDs.

Short names and unfingerprinted long labels retain their exact existing paths with `case_label_mode=EXACT` and `original_case_id` equal to their directory case label. Missing source SHA is **not silently replaced by a hash of a filename**. Historical manifests lacking all three new keys remain valid and readable.

`inspect_case_manifest` now recomputes the source-bound compact name from the saved full label, recorded stage and declared source hash. Tampered original labels, changed declared hashes, missing source basis or altered label modes produce `COMPACT_CASE_ID_MISMATCH`; `record_case_status` then refuses status updates. New runs continue to use unique run IDs beneath `RUNS/<STATE>/<CASE_ID>/<RUN_ID>`, and historical result files are not moved or deleted.

This improves path lengths for source-hashed manifested runs across analysis stages. **It does not change legacy ESM calculations written directly by `analysis_output_folder` / `write_outputs`**, which require a separate writer-plus-reader migration under Issue #177. A 12-hex token labels a case; engineering acceptance still requires complete source, support, load, mass, material and result identities. Tests: `tests/test_compact_manifested_runs_20261124.py`, existing output-contract and saved-case suites. Native ETABS/OpenSees evidence was unavailable for this filesystem-only patch.


## 2026-11-24 — source-script SHA as a separate compact-label basis

`create_case_run(..., source_script_sha256=None)` accepts an independently supplied 64-hex digest of a source Python model-builder script. It never calls the script or treats its digest as an assembled OpenSees model or native ETABS EDB SHA. For **new** run names longer than 48 characters, compact-source precedence is `MODEL_SHA256` (already assembled identity) then `SOURCE_EDB_SHA256` (native file identity) then `SOURCE_SCRIPT_SHA256` (source code identity only). The full original human case label, all supplied hashes and selected basis are stored in the existing case manifest. Source script SHA values are validated as 64 hex characters, and `inspect_case_manifest` rejects a tampered source-script hash or altered compact identity; historical manifests without this optional field remain readable.

`prepare_history_run` (LTHA/NLTHA) already fingerprints the source script to create a compact case name and previously stored that digest only in `HISTORY_INPUT_PROVENANCE.json`. Its new case manifest now records the same `source_script_sha256`, without replacing either absent `model_sha256` or `source_edb_sha256`. Its existing short case names, separate ULS/SLS, model length units, source script provenance and full-history gates are unchanged. For a preformatted short case name, `case_label_mode=EXACT` remains correct; a script SHA is identity metadata, not material/solver acceptance.

Regressions: `tests/test_modal_script_case_provenance_20261124.py`, `tests/test_history_run_output_contract.py`, `tests/test_compact_manifested_runs_20261124.py`. No physical model, EDB, material, rebar, load or native ETABS/OpenSees solve was inspected or altered.

## 2026-11-29 — malformed compact provenance values

The central manifest inspector now rejects non-string compact source basis values as COMPACT_CASE_ID_MISMATCH rather than raising TypeError for a JSON array or object. The existing tampered-manifest regression now covers eight additional malformed basis values, checks the structured failure, and ensures record_case_status refuses invalid manifests. No run statuses, original manifests, or engineering equations are changed.

Evidence at baseline `0ba95f47400d4e22c561630143671c375f3fe8c9`: isolated replay of the exact compact-basis branch (with boundary helper stubs) produced four TypeErrors across eight malformed JSON values; the one-line type guard produced eight expected rejection outcomes. Full-module regression is submitted to repository CI; native analyses are not implied.


## 2026-12-01 — reuse immutable report style values

`style_workbook` now constructs the header font, header alignment and body alignment once per call, sharing their immutable style values across generated workbook cells. Existing fills, cell traversal, width sampling (first 300 rows), freeze panes, filter behavior, formula strings, numeric values and number formats are unchanged. No private openpyxl APIs, write-only conversion, row sampling of required numerical evidence or file format changes. No cache across workbooks.

Controlled local benchmark: Python 3.13.5, openpyxl 3.1.5, Linux; a response sheet with 25 headers and 2,000 rows of 25 numeric values (`i * 0.123456789012345 + j`, i=0..1999, j=0..24), one empty sheet and one sparse sheet (A1 text, D5=3.5, existing freeze panes/filter/number format). Five alternating repetitions, fresh workbooks before every measurement, elapsed styling only (workbook construction, ZIP serialization and GC excluded). Median original 0.686226869 s; optimized 0.251228529 s (2.7315x, 63.39% less styling time). The first pair of workbooks was saved to memory; all seven ZIP members under xl/ matched byte-for-byte, including the three sheet XML files and styles.xml. ZIP container timestamps and document properties were not compared. Peak memory, complete export performance and native Windows timing are not measured.

Regression: `tests/test_unified_output_contract.py` checks fixed constructor counts, in-memory value preservation, formula and numeric round-trip, number formats, sparse/empty sheets and existing freeze/filter settings. No timing thresholds in CI. Source EDB, original workbook and solver outputs are not modified or validated by this presentation change.


## 2026-12-07 — Manifest status publication

`record_case_status` compares the bytes it will update with the SHA-256
returned by `inspect_case_manifest`. It passes that digest to
`atomic_json(..., expected_sha256=...)`, which checks the destination again
after the replacement file is staged. A detected change prevents replacement.
The digest check and the atomic file replacement remain separate filesystem
operations. All callers continue to use the existing manifest schema and
status vocabulary.

Shared JSON and CSV writers use the same symbolic-link and junction detection
as review-bundle publishers. The writer checks each destination and its
ancestors before staging and before publication. Relative destinations and run paths are anchored to the working directory at call entry and keep their existing return form. [Shared link check](export_mirror.py.md)

## 2026-12-01 — optional non-durable `atomic_json(..., durable=False)`

`atomic_json(path, data, *, durable=True)` gained a keyword-only `durable` flag. The default (`True`) is unchanged: temp file, flush, `os.fsync`, linked-target rechecks, `os.replace`. With `durable=False` only `os.fsync` is skipped (the stream is still flushed); the temp file, `os.replace`, symlink checks, cleanup and the JSON bytes are identical, so a reader never observes a half-written file. Every existing caller keeps the default except the per-artifact sidecars in `components/shared/timing.py`. `write_table` and other writers are untouched.

Limitation: after an operating-system crash or power loss, a `durable=False` file may be empty or stale. Use it only where a durable file holds the same record.

Tests: `tests/test_timing_metadata_structure.py` (`SidecarDurabilityTests`) spies `os.fsync` and compares bytes of both modes. The change affects file I/O behaviour only; it is not an ETABS/OpenSees result or engineering acceptance.


## Shared calibration reservation

`reserve_fresh_calibration_directory` is the common Module 08/09 output reservation. It refuses linked ancestors and existing result bundles; the Steel02 GUI may pre-create only its declared log. An exclusive marker prevents accidental reuse. A failed run can retain partial files; use a new folder. It is not a multi-file transaction or a defense against arbitrary concurrent external directory replacement.

## 2026-12-06 — ambiguous case manifest keys

The existing shared case-manifest reader now rejects duplicate JSON keys at every object level (including equal values, Unicode-escaped aliases and objects in arrays). Inspection returns the existing UNREADABLE_CASE_MANIFEST diagnostic with UNKNOWN solver status. Status publication uses the same decoder and refuses an invalid manifest without rewriting it. UTF-8 with an optional BOM is supported by both readers; ordinary unique-key payloads, field order semantics, output format and schema remain unchanged. This is a syntax/identity check, not native convergence or engineering certification; concurrent file mutation between inspection and status update is not fully prevented. The local CPython 3.13.5 decoder replay on temporary files had 4/10 expected outcomes before and 10/10 after, with three valid payloads equal and input bytes preserved. Full production regression for every existing STAGE_FOLDERS entry is in tests/test_unified_output_contract.py; fresh CI required. No solver timing or physical-model change.

## Modal result bytes

When a modal case manifest contains `modal_result_sha256`, the value must be a valid SHA-256 digest. `read_saved_modal_result` checks the digest against the JSON bytes it returns and rejects a mismatch. Older cases may omit this field and continue through their existing completion and source checks. [Modal publication guide](../modal/gui_and_reports.py.md#completed-result-checksum)
