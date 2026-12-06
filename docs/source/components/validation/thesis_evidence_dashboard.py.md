# Thesis evidence dashboard — source guide

Source: [thesis_evidence_dashboard.py](../../../../components/validation/thesis_evidence_dashboard.py)

This is a **read-only provenance and stage-dependency screen**, NOT a substitute for the repository's existing physics gates, native OpenSees runs or NBC 105:2025 design checks. It reads a reviewer-authored JSON manifest, hashes each locally referenced evidence file and emits a status CSV for Excel, audit JSON and optional Matplotlib PNG. It never edits ETABS, OpenSees, ground motions or result files.

The stages follow [canonical run order](../../../review/00_CANONICAL_RUN_ORDER_AND_NAMING.md) and the [P0 issue ledger](../../../review/00_ACTIVE_CODE_ENGINEERING_REVIEW.md). A claimed VERIFIED stage is blocked if files are missing, SHA256 differs or a preceding stage is unverified. Source identity can never prove physical correctness; `engineering_accepted` is always false.

Unknown stage IDs are rejected before evidence collection or report writes, including when all canonical stages are declared verified. Non-string status values are rejected with a descriptive ValueError. Missing canonical stages retain NOT_STARTED status; the dashboard does not promote them.

The command checks the destination of every requested report against the manifest and every evidence path before writing any report. It refuses paths that refer to any of those input files.

Run tests: [verify_thesis_evidence_dashboard.py](../../../../tests/verify_thesis_evidence_dashboard.py).

### 2026-12-04 scoped integrity review

Baseline: `c9adc174aae6a4f83534778bebf25ce49ee67024`. The launcher and complete dashboard implementation and regression test source were inspected, along with the shared hash helper, relevant output guard and earlier Stage 37 ledger. The JSON decoder now rejects duplicate keys (including nested evidence entries) and non-standard constants before output. Unresolvable paths abort before publication; file-read errors block identity rather than terminating the audit. SHA-256 validation is evaluated once per evidence entry; no file digest is cached, so separate stage references are still checked against actual file bytes. The public v1 schema, filenames, exit codes for valid manifests, stage order and non-approval semantics are unchanged.

References: [Python JSON decoder](https://docs.python.org/3.12/library/json.html#json.loads), [Python pathlib](https://docs.python.org/3.12/library/pathlib.html), [shared file hashing](../shared/file_hashing.py.md), [prior Stage 37 review](../../../review/ledger/20261129_AF39D18_STAGE37_MANIFEST.json). These are software rules, not new NBC clauses or numerical modeling parameters.

Regression coverage added for duplicate keys, invalid constants, unreadable files and invalid paths. CI execution and Windows/native evidence verification are separate acceptance gates; no measured speedup or native solver acceptance is claimed. Reports remain individually written rather than transactionally published as a bundle; concurrent source modification is outside this identity screen's guarantee.

### 2026-12-04 follow-up — exact declaration and report protection

The launcher binds its output to one manifest byte snapshot using SHA-256. Report outputs are mutually alias-protected and staged before individual atomic publication; preserve CSV BOM and close the plotting figure on failure. Previous reports survive a generation failure. This is not a multi-file transaction or proof of immutable evidence during concurrent file changes. See the program guide for operational limitations. Tests cover snapshot identity after source mutation, hard-link collision and plot failure. No solver/model or numerical policy changed, no new runtime benchmark.

### 2026-12-04 follow-up on `6391a924`

The audit reuses digests only within one run for the same resolved path and observed device, inode, size, nanosecond mtime and ctime. It checks metadata before and after hashing and on reuse. The new tests exercise changed bytes during a hash, repeated evidence, concurrent publishers, partial replacement failure, retained recovery files, and expanded home paths. The PNG uses an isolated Agg canvas. See the [program guide](../../../programs/37_THESIS_EVIDENCE_DASHBOARD.md) for the report lock and recovery procedure.

### 2026-12-06 — final evidence-version consistency (Module 34)

After all stage references have been processed, recheck the device, inode, size, nanosecond mtime and ctime of every successfully hashed evidence path. If a previously hashed file disappears or has a different observed version, abort the audit before publishing new JSON/CSV/PNG reports; preserve previously published reports. Stable files are still hashed only once per audit; no additional full-file hash pass. The stage schema, dependency order, normal incomplete-stage diagnostics and identity-only/non-approval meaning remain unchanged. This is a final metadata consistency screen, not an atomic snapshot or a guarantee against changes after the final check, filesystem races or metadata-preserving mutations. Use immutable local evidence when generating reports. Regression: `tests/verify_thesis_evidence_dashboard.py`.
