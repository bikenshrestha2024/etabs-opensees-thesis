# Categorized ETABS export mirror

**Purpose**: Make the selected original ETABS-to-OpenSees export easier to inspect without breaking the numerous legacy flat-path readers.

**Run**: python 03_ORGANIZE_ETABS_EXPORT.py "<selected-export-folder>"

**Inputs**: selected local ETABS export directory, with generated root-level JSON, CSV, XLSX, XLSM, HTML, Python and text artifacts. The original EDB is not copied or modified. No recursive scan is performed. Private source registries are excluded.

**Outputs**: 01_ETABS_EXPORT with 00_MANIFEST, 01_SOURCE, 02_MAPPING, 03_LOADS, 04_VISUALIZATION, 05_AUDITS, 06_CONFIG, 07_LOGS, 08_PROCESSING and 09_REVIEW *as applicable*. Nonempty categories are created on demand. The JSON manifest includes original/categorized paths, size and SHA256. Existing destination with different content causes explicit error.

**Side effects**: copies generated output bytes locally; source files are untouched. Does not rewrite imports or move/rename files. Not a completed canonical path migration. This approach temporarily duplicates disk usage, so review available space before running on a large export.

**Units**: no numerical data conversion; bytes copied exactly. No scientific equivalence claim.

**Test**: python -m pytest tests/test_export_mirror.py -q (not native solver validation).

**Engineering decision**: downstream open/analysis scripts still use original paths. Only after all readers and writers use a model SHA-aware manifest resolver should the flat paths be deprecated. Source EDB remains read-only.


## 2026-11-15 fail-closed batch preflight

The mirroring tool now hashes and checks **all** candidate destination files before creating a categorized copy. This prevents a late pre-existing SHA conflict from leaving earlier files copied in a partially updated mirror. It also rejects a symlinked user-selected root and refuses an existing symlinked manifest. A source change during copying is caught by checking the temporary copy's digest before publishing. This prevents known preflight conflicts, but **does not provide cross-file transactional rollback on disk/permission failures or protect against arbitrary concurrent filesystem races**. Source EDB/Excel remains untouched; only generated mirrors are copied. Regression coverage includes a conflicting last file and a symlinked input root.


## 2026-11-15 — automatically requested copy-only categorized files

The export UI now calls this existing fail-closed copier (default-on option) after conversion/rebuild, instead of requiring the user to know to run `03_ORGANIZE_ETABS_EXPORT.py`. Flat path consumers remain unchanged: no generic root-file deletion or unsafe migration. Existing categorized SHA conflicts stop the mirror copy, report an explicit diagnostic, and preserve the original source and prior snapshot. Full stage-native outputs require coordinated writer+reader migrations, tracked separately.

The conversion worker excludes `ETABS_OpenSees_Conversion_Log.txt` during automatic mirroring. The GUI appends to it until the worker exits. The manifest records the exclusion and the original live log remains at the export root. The completion dialog reports the categorized-copy outcome separately from the assembly outcome. A manual mirror run after the conversion can include the closed log.

New files publish with a no-replacement operation after their SHA-256 check. A concurrent writer that creates the destination first retains its file, and this mirror attempt reports the conflict.


## Shared file fingerprint implementation

Source-file byte fingerprints now use the existing `components.inputs.project_output_layout.sha256_file` streaming SHA-256 implementation. The export mirror's `_digest` and gravity staging's `file_sha256` remain compatibility aliases; all existing caller-side link, source identity, copy and atomic-publication checks remain in place. This change does not establish workbook contents or physical engineering acceptance. Regression: `tests/test_project_output_layout_v171.py`, `tests/test_export_mirror.py`, `tests/test_gravity_evidence_stage.py`, `tests/test_folder_audit.py`.

## 2026-12-04 — input and manifest preflight

Check lexical selected path and ancestors before resolution (symlinks and Python 3.12 junctions). Reject non-directory manifest/category parents and non-file manifest destinations before copying. Reuse canonical atomic JSON for the replaceable navigation manifest, including cleanup after serialization failure; formatting changes but manifest fields do not. No arbitrary concurrent path-substitution or whole-batch rollback guarantee. Tests: `tests/test_export_mirror.py`.


## 2026-12-04 — one selected owner and independent copy integrity

The canonical Module 03 CLI resolves an existing nested canonical/legacy selection to the owning export once, after the lexical link check. Mirror, index and folder audit use that same root. Direct mirror callers still pass an explicit export directory. The shared eligibility predicate keeps audit and mirror exclusions identical. Source aliases (hardlinks to the original) are refused; an existing copy with unequal size is rejected before any content hash, since unequal lengths cannot be identical bytes. Equal-size candidates still undergo full SHA-256 checks. Existing-copy reuse rechecks the source SHA after preflight, and new copies retain temporary-file length and SHA checks plus a link preflight before publication. No persistent hash cache, timestamps-as-hash substitute, file moves or overwrite of source/categorized evidence. This is not a concurrent filesystem transaction.

Regression tests cover nested selection, missing selection, unequal length early rejection, source mutation during preflight, hardlink aliases and linked stage-index output. No speedup percentage is claimed before actual benchmarking. The intentional extra source hash for reusing existing copies is a correctness cost, not a performance claim.
