# Thesis evidence dashboard — source guide

Source: [thesis_evidence_dashboard.py](../../../../components/validation/thesis_evidence_dashboard.py)

This is a **read-only provenance and stage-dependency screen**, NOT a substitute for the repository's existing physics gates, native OpenSees runs or NBC 105:2025 design checks. It reads a reviewer-authored JSON manifest, hashes each locally referenced evidence file and emits a status CSV for Excel, audit JSON and optional Matplotlib PNG. It never edits ETABS, OpenSees, ground motions or result files.

The stages follow [canonical run order](../../../review/00_CANONICAL_RUN_ORDER_AND_NAMING.md) and the [P0 issue ledger](../../../review/00_ACTIVE_CODE_ENGINEERING_REVIEW.md). A claimed VERIFIED stage is blocked if files are missing, SHA256 differs or a preceding stage is unverified. Source identity can never prove physical correctness; `engineering_accepted` is always false.

Unknown stage IDs are rejected before evidence collection or report writes, including when all canonical stages are declared verified. Non-string status values are rejected with a descriptive ValueError. Missing canonical stages retain NOT_STARTED status; the dashboard does not promote them.

The command checks the destination of every requested report against the manifest and every evidence path before writing any report. It refuses paths that refer to any of those input files.

Run tests: [verify_thesis_evidence_dashboard.py](../../../../tests/verify_thesis_evidence_dashboard.py).

## 2026-12-04 — manifest, file and report integrity

The CLI rejects duplicate JSON member names, including conflicting statuses or stage declarations. The emitted `manifest_sha256` binds the JSON report to the original manifest bytes, including a BOM when present. Incoming stage identifiers, evaluated statuses and CSV columns retain their existing definitions. See [RFC 8259 §4](https://www.rfc-editor.org/rfc/rfc8259#section-4).

The audit uses the shared SHA-256 helper. It records a digest once per resolved file for that audit and checks the file's identity, size and modification metadata around the read and before reuse. An unreadable, missing, inconsistent or changing file blocks the stage. A fresh invocation reopens the files. The audit observes the file state during review. Keep source inputs stable throughout the run.

`save_reports` prepares the requested JSON, UTF-8 BOM CSV and optional PNG in a temporary directory on the destination filesystem. It checks protected inputs and destination types, then serializes publication under a same-directory lock. JSON publishes last. Each replacement is atomic and attempted replacements already made are rolled back after an ordinary publication error. If restoration fails, the command reports the retained backups under `.stage37-publish/previous` and keeps the directory locked. After confirming the writer has stopped, copy the backup files to a safe folder, close programs that have the reports open, and restore or regenerate the reports before removing the recovery directory. An abrupt process termination can interrupt the group. Run with `--png` to replace an older PNG.

The PNG uses the existing stage descriptions, explicit text for each status and an aggregate count of verified identities. It renders with the Agg canvas and requires Matplotlib only for `--png`.
