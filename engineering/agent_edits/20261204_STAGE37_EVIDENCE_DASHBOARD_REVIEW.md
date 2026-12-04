# Stage 37 thesis evidence dashboard review

Review date 2026-12-04. Editor OpenAI Codex. Baseline `c9adc174aae6a4f83534778bebf25ce49ee67024` on `main`. Working branch `fix/stage37-evidence-integrity`. The implementation change and the review record are tracked together in the pull request. The isolated checkout preserves the previous Stage 38 work.

## A. Purpose and integration

`37_THESIS_EVIDENCE_DASHBOARD.py` is the numbered CLI entry point for `components.validation.thesis_evidence_dashboard.main`. The runner reads an operator-authored JSON manifest and a set of referenced local files, resolves stage references, verifies file SHA-256 identities, and checks the order of declared `VERIFIED` stages. It writes JSON and Excel-compatible CSV, with an optional static PNG. It returns 0 when all 11 file-identity gates match and 2 when a valid manifest has incomplete identity evidence.

Stage 37 is a reporting reader for the expert-reviewed files produced elsewhere in the thesis pipeline. The launcher index and Windows run sheet refer to it. Stage 02 readiness and the canonical GUI link to different workflows. Stage 37 preserves the existing evidence classification and `engineering_accepted: false` output. The first-read project contract retains 32 physical supports, 44 shear-wall mesh points, the full 1.0D + 1.0L gravity benchmark, and the separate NBC Table 5-1 seismic-weight purpose. The dashboard performs no solver or design calculations. See the [canonical run order](../../docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md) and the [Stage 37 guide](../../docs/programs/37_THESIS_EVIDENCE_DASHBOARD.md).

## B. Review inventory

| File | Role | Inspected scope | Finding and disposition |
| --- | --- | --- | --- |
| `37_THESIS_EVIDENCE_DASHBOARD.py` | Canonical CLI launcher | All 10 lines, Git blob `a61a5ce3c55f1e5e12ee75b4944bc79f15ea4434` | Existing `SystemExit(main())` carries status codes. Exercised through a real subprocess. |
| `components/validation/thesis_evidence_dashboard.py` | Manifest parsing, stage dependency check, reports | Baseline lines 1–160, blob `e4bcd0d01176cdc773e5a2413781ee935aa594d8`, and candidate changes | Corrected malformed input handling, same-file hashing, report publication, and PNG presentation. |
| `components/inputs/output_contract.py` | Shared source-overwrite guard | Lines 84–145 and 148–184 for related writer conventions | Existing same-file check handles resolved paths and hard links. Reused for all requested Stage 37 reports. |
| `components/shared/file_hashing.py` | Shared byte digest | Lines 1–66 | Stage 37 delegates to the shared implementation. No hash algorithm changes. |
| `tests/verify_thesis_evidence_dashboard.py` | Existing manifest and output regression contract | Baseline 1–117, blob `362c314c277da489d2e732298ebef54b4eb95114`, and new regressions | Baseline stage validation retained. Added duplicate JSON, mutation, malformed path, manifest digest, hard-link and publication checks. |
| `docs/programs/37_THESIS_EVIDENCE_DASHBOARD.md`, source guide and canonical run order | User operation and engineering scope | Complete Stage 37 guides and run-order dashboard mapping | Documented the severity boundaries, report provenance and retry behavior. |
| `docs/validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md`, `docs/00_THESIS_ACCEPTANCE_GATES.md`, `.github/workflows/nltha-quality.yml` | Downstream use and integration | Stage 37 references, G00–G10 gate table and focused CI invocation | Verified wiring. Model, wall and device acceptance remain separate native work. |

The original Stage 37 review at `af39d189` and merged PR #286 already covered unknown IDs and malformed statuses. The current review retained those fixes. No open PR listed the Stage 37 launcher or implementation when checked. [Prior Stage 37 review](../../docs/review/ledger/20261129_AF39D18_STAGE37_MANIFEST.json)

## C. Corrections and verification

| Issue | Root cause | Correction and evidence |
| --- | --- | --- |
| Ambiguous manifest could pass | Python's default decoder kept the last duplicate stage declaration | Reject duplicate object names before reports are written. A fixture with conflicting declarations reproduced the baseline behavior. The JSON output also carries the exact source-manifest digest. |
| Bad evidence reference could interrupt all rows | Path resolution errors propagated out of the stage loop | Report the invalid path on its stage and block dependent claims. The embedded-NUL fixture now produces an audit result. |
| A file changed during verification could receive a verified status | The previous hash read did not check whether the observed file had changed | Confirm path identity, file size and modification metadata around hashing and before reuse. A controlled mutation between reading and reporting is blocked. |
| Repeated stages rehashed the same large file | Stage iteration always reopened and hashed each evidence reference | Keep one digest per resolved file per audit while its observed metadata match. The repeated-file fixture performs one hash and retains the same statuses. |
| A render or final file error could leave mismatched reports | JSON, CSV and PNG were written directly to their final names in sequence | Prepare a complete set first, protect every destination, serialize publication, replace each file atomically and restore already-replaced reports on ordinary failure. A render-failure fixture preserves the previous set. Real hard-linked output names receive separate JSON and CSV files. A simulated locked JSON restores the previous CSV. If a second file lock prevents restoration, the fixture confirms that the previous copy remains in the recovery directory. |
| PNG status labels could run outside the plot and mix state information on different ends of a binary axis | Binary-width bars used one layout for verified entries and another for other states | Use one ordered table with status text in the same column for all stages. Inspected the rendered mixed-state and all-verified fixtures. |

## D. Governing sources and verification limits

| Item | Source and disposition |
| --- | --- |
| Stage and file identity | SHA-256 of exact local bytes through the project's shared hash code. Compared with Python `hashlib` on the synthetic manifest and workbook. Identity says which evidence bytes were observed. |
| Duplicate JSON names | IETF RFC 8259 (2017), §4 recommends unique object member names and describes divergent duplicate-name handling. Stage 37 applies a strict unique-name rule. [RFC 8259 §4](https://www.rfc-editor.org/rfc/rfc8259#section-4) |
| Engineering references | DUDBC NBC 105:2025 §5.2/Table 5-1 and §9.3 govern the separate engineering work. Stage 37 screens file identity for reports from that workflow. Numerical solver correctness, material validation, and design approval remain separate G00–G10 evidence. [Official standard](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) · [Thesis gates](../../docs/00_THESIS_ACCEPTANCE_GATES.md) |

## E. Performance and parity

Same Linux Python 3.12.14 interpreter, shared synthetic 32 MiB file referenced once by each of 11 stages, and nine alternating runs after warmup. Median audit time fell from 0.2874 s to 0.0397 s, a 7.23× speedup for this workload. Peak process RSS was 14,080 KiB on both sides. All valid audit result fields were exactly equal. The timed operation excludes report writing and PNG rendering. Speedup depends on how often stages refer to the same file.

## F. Executed verification

| Check | Expected and observed |
| --- | --- |
| Baseline focused pytest | 17 passed across Stage 37 and shared hashing before fixture additions. |
| Red/green reproduction | Five newly added assertions failed on baseline. The corrected implementation passed the duplicate, malformed-path, file-mutation, redundant-hash, and render-failure checks. Additional publication fixtures exercise a blocked publisher and exported reports. |
| CLI and artifact checks | The mixed-stage case returned 2. All stage identities in a second test case returned 0 with `engineering_accepted` false. The XLSX used as evidence was synthetic, its populated worksheet was read using openpyxl read-only mode, and the workbook SHA was preserved. The emitted CSV and JSON stage statuses matched. Matplotlib produced both PNGs on the Agg canvas. |
| Static, local suite and GitHub verification | Python compilation, reference-tag and literature-map checks passed. The initial implementation ran 3,147 tests with seven skips. Exact-head results are recorded in the pull request. |

## G. Documentation and register

The canonical Stage 37 and source guides describe duplicate key handling, per-audit hash reuse, report formats, and publication retry. The cumulative semantic-review ledger links this record. Earlier source attestations and historical review records remain available.

## H. Production integration

The candidate targets `main`. Use the exact GitHub CI results on the pull request to decide integration. The pre-existing repository audit attestation failures are separate from Stage 37's authority. Source files, EDBs, workbooks, archived reports, and synthetic test output were excluded from commits.

## I. Limits and continuation

- Use the actual Windows thesis manifest and registered evidence for a project checkpoint. Compute each source hash independently, run `37_THESIS_EVIDENCE_DASHBOARD.py --manifest … --output-dir … --png`, save the reports with that manifest, and apply the underlying project gates. No actual project manifest, ETABS EDB, source workbook, or native project history was available for this dashboard review.
- When an interruption or a failed restore leaves `.stage37-publish`, confirm the previous publisher has stopped and back up `.stage37-publish/previous` before clearing it. Close any open Excel or report files before restoring or regenerating the set. A hard system interruption can occur between individual replacements.
- Use Windows CI and the project workstation for subsequent Windows-specific visual and filesystem checks. Linux screenshots used synthetic evidence. Stage 37 software changes are independent of the previously reported solver and data-equivalence gates.

## J. Acceptance assessment

| Dimension | Status |
| --- | --- |
| Dashboard code, file identity and status logic | CORRECTED. Focused software regressions and artifact checks passed. |
| Numeric precision and performance | SOFTWARE VERIFIED for exact digest/result parity and repeated-file audit timing. |
| Documentation | Existing program and source guides plus cumulative review updated. |
| Native building, structural correctness and NBC acceptance | BLOCKED pending underlying source-matched evidence outside this dashboard review. |
| Production integration | Pending exact-head CI and repository acceptance gates. |
