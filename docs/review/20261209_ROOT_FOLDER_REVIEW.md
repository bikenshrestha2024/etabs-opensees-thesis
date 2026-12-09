# 2026-12-09 — Folder review 1: repository root (static review only)

Baseline commit: `e124ea7b9022b4e4f6a2dfd12c5492f9cf8f4b47` (main, PR #641). Scope: the root level only; subfolders are reviewed one at a time in later iterations. This is a static review: no native ETABS/OpenSees run, no physics or source-code change, no file moved.

## Measured facts (reproduced with `tools/audit_active_repository.py` and a directory scan)
| Item | Result |
|---|---|
| Numbered root launchers `NN_*.py` | 36, numbers 01–36, **0 duplicates, 0 gaps** |
| `--strict-numbering --strict-navigation --fail-on-missing-canonical` | Passes: 992 active Python modules, 0 missing canonical, 0 missing source guides, 0 syntax errors |
| Non-numbered root files | 118 (96 carry a `_V###` label; 73 are `.py`) |
| Root directories | 54, of which 23 are version-labelled evidence folders (`Worked_Example_V132…V141`, `Verification_V143…V160`, `Saved_Project_V156`, …) |
| Active code importing a root `OpenSees_*_V###` module | 241 files under `components/ src/ tools/ tests/` plus the main GUI |

## Finding R1 — the numbering-standardisation brief is out of date
The brief (`Repo_Improvement`) describes duplicate prefixes 01–18/20–22 and missing 23–26, 28, 31. At this commit none exist: the launchers are already a unique, gapless 01–36 sequence resolved by `components/shared/workflow_registry.py`, with retired names handled by `tools/run_workflow.py`. No launcher renumbering is needed or proposed. A rename would only break the 36-launcher contract and the historical stage mapping.

## Finding R2 — the real root-level clutter is versioned modules, not launcher numbers
Root keeps 73 versioned `.py` modules (e.g. `OpenSees_Analysis_Stack_V108.py` and `_V110.py`, `NBC105_Analysis_Settings_V108.py` and `_V109.py`). `CORE_RULES.md` forbids new version-numbered active duplicates. Because 241 active files import these names, a move is a writer-plus-reader migration (AGENTS.md "Export-case folder organization"), not a cosmetic rename.
Proposed order (each its own reviewed PR, with `tests/` run before and after): (1) pairs of same-family modules (`Analysis_Stack` V108/V110, `Analysis_Settings` V108/V109): decide the canonical one from the import graph, then re-point and archive the other with a forwarding shim; (2) single-version modules into `components/` or `src/` behind unchanged import names; (3) version-labelled evidence folders left in place (immutable evidence) and indexed instead.

## Finding R3 — stray non-source files at root
`REGRESSION_V134.log`, `CODE_REVIEW_INVENTORY_V134.csv`, `WORKBOOK_SCALING_REVIEW_V132.csv`, `BUILD_INTEGRITY_V134.json`, `FILE_MANIFEST_V138.json`, `MANIFEST_V167.json`, `MODULE_INDEX_V142.json` are generated records. Candidates for `archive/` or a records folder once readers are checked (`tools/` and `tests/` may reference them). Not moved here.

## Finding R4 — output structure (requested "uniform and robust")
The stage layout `01_ETABS_EXPORT … 07_NONLINEAR_TIME_HISTORY` under the selected export case is already canonical (AGENTS.md; `docs/OUTPUT_FOLDER_STANDARD.md`). Next folder reviews should check that every writer in `components/` uses the shared stage-path helper rather than building its own path; that check belongs to the `components/` review, not this one.

## Not done / blocked
- No file moves, renames or deletions (R2/R3 need per-file consumer audits first).
- No native verification; physical engineering gates (768.045 kN reaction residual, first-step wall failure, M0–M6 NLTHA) remain open and are untouched.
- CI status for this commit not inspected: GitHub Actions results were not reachable in this session.

## Next exact action
Review folder 2 (`01_ETABS/`) and then continue down the root folder list in order; before any R2 move, build the import graph for the `Analysis_Stack` and `Analysis_Settings` pairs.

## Current main recheck

Inspection baseline `72f56a485c86cc9f9623ac265c0c2a3ed273512f`. Integration parent `551b1fdfc60e2d62d17d9b8074fde54c8939af89` includes the parallel folder, versioned-pair and gravity reviews. The original snapshot above remains historical. This checkpoint follows the supplied sequence 00 preflight, 01 root namespace, 02 first folder, 03 paper intake, 04 direct NLTHA and 05 thesis execution. The changelog describes older prompt revisions. Current Git and the repository contracts determine implementation and evidence status.

### 01 — Launcher and output review

| Check | Finding |
|---|---|
| Numbering and navigation | Strict audit passed for 994 active Python files. All 36 registered root launchers and program rows were present. Duplicate numbers, gaps, invalid or linked launcher paths, case-insensitive launcher collisions, missing audited source guides, syntax errors and program-index link findings were all zero. |
| Compatibility | All 56 registered historical aliases resolved, including `03_GRAVITY.py` → `17_GRAVITY.py` and `38_DIRECT_EXISTING_NLTHA.py` → `31_DIRECT_EXISTING_NLTHA.py`. Real CLI help matched between Module 31 and its historical alias. The existing GUI dispatch regression passed. Native visual navigation and a full dynamic call graph remain unverified. |
| Active references | The audit scanned 4,485 of 4,694 tracked paths for known launcher names and found 2,520 candidate references. A static scan of all 36 root launchers found zero literal references to a different numbered launcher. Dynamic package-mediated calls and the disposition of every historical name occurrence remain open. |
| Root tree | 155 tracked top-level files, including 36 numbered launchers, and 56 tracked top-level directories. 65 tracked Python module names contain a version token, and 23 tracked top-level directories have terminal version tokens. The versioned evidence trees retain their original identities. |
| Root import graph | The CSV records all 65 modules, baseline blob and last-change commit, declared owner when available, and separated import, Python string and documentation/script references. It found 86 distinct static importer paths, 65 distinct Python paths with literal candidates and 71 documentation/script paths. Scope is tracked root files and active code, tests, workflows, review and guide directories. Computed dynamic destinations and archived runtimes remain outside these counts. [Root versioned module inventory](ledger/20261209_ROOT_VERSIONED_MODULE_REFERENCES.csv) |
| Output layout | `audit_output_writer_reader_pairs.py --repo . --report-dir <local-dir> --fail-on-parse` parsed 483 files with zero errors. It recorded 1,375 possible writes, 953 possible reads, 89 executable legacy literals and 351 files requiring producer/consumer review. A helper's output directory can already be managed by its caller. Verify a whole writer/reader path and reopen the saved case before migrating it. [Output standard](../OUTPUT_FOLDER_STANDARD.md) |

The separate four-file review traced the two version pairs to their active and historical callers. This checkpoint extends the inventory to all 65 versioned root names. Keep the four compatibility names. Start any later migration with the concrete export-generator and standalone-runtime reader tests, using at most eight moves per PR. Physical behavior parity for any relocation remains unverified. [Versioned-pair decision and archive references](20261209_VERSIONED_PAIRS_DECISION.md)

Carefully distinguish `MANIFEST_V167.json` at the repository root from manifests with the same name inside release directories. The V132, V160 and Lu archive readers use that basename for historical inputs. Candidate generated records remain in place pending exact-path owner, reader and digest checks.

Reproduce the numbering and path checks with `python tools/audit_active_repository.py --strict-numbering --strict-navigation --fail-on-missing-canonical --tracked-launcher-references --output <local-json>`. The root module inventory uses Git-tracked filenames with `_V<digits>`, AST import and literal scans, tracked Markdown/workflow/script references, and the file's Git blob and most recent path commit. It is a migration queue.

### 02 — `01_ETABS/` review and handoff

| Path and baseline blob | Coverage | Finding |
|---|---|---|
| `01_ETABS/README.md` · `44b5de5416f5084abc02868296bb623dcb4f2013` | 26/26 lines, 1/1 tracked file, 11 local link occurrences | Verified the gateway links and followed both entry points and the transfer receipt. Updated the Module 31 navigation, optional-receipt semantics, hash-audit description and diagnostic sequence. |
| `components/inputs/export_mirror.py` · `98ae2c2bcc2dcaaf68b029488accea51c8421329` | Lines 1–184 | Categorizes eligible copies and independently checks digests. EDB sources and incomplete or private artifacts are excluded. |
| `components/inputs/folder_audit.py` · `b736f11755ce155c8b819bb04c1b8adb2e1041ab` | Lines 92–220 and 295–360 | Module 04 reports mirror issues, ownership and audit results. The SHA comparison is controlled by `--skip-hash`. |
| `components/inputs/output_layout.py` · `6a5ebb3a9c2e5ccd9b61c35e1feab82c2eb1ed0b` | Lines 263–320 | Modules 03 and 04 refresh the same export-owned stage index after publishing their reports. |
| `components/inputs/project_output_layout.py` · `84cd45b6f9b95541735b505ca9f9a435bd4bb9bc` | Lines 1–75 | An unfinished transfer blocks the handoff. A receipt, when present, must bind to the selected assembly report. |

The only file inside the target folder is the Markdown gateway. Its owners and readers extend into other folders. The linked-path regression passed with 74 tests and 141 subtests, with 1 test skipped, at the pinned base. The live Windows export, native workbooks and a full transitive semantic review remain open. Earlier native and documentation decisions are retained in the existing records. The Codex token skill is `token-efficient-thesis` and the Claude adapter is `token-saving`. Both `05_AI_TOKEN_SAVING/` and `07_REVIEW_MAIN/` exist. Private ChatGPT, Codex, DeepSeek and Claude conversation exports were unavailable. [Prior ETABS edit evidence](../../engineering/agent_edits/2026-12-06/01-etabs-output-index.json)

The folder handoff covers `01_ETABS/` at the baseline above with 1 tracked / 1 inventoried / 1 fully opened / 1 edited / 0 stale. The parallel review on `main` covers the six subsequent gateway folders. Next, review `components/` in bounded slices, starting with Module 31's direct writer/reader handoff and the linked ETABS adapter boundary. The priority native task remains the verified conventional Kobe pair. [ETABS baseline review](20261209_01_ETABS_FOLDER_REVIEW.md) · [OpenSees through Review gateway coverage](20261209_FOLDERS_02_TO_07_REVIEW.md)

The 2026-12-09 release check through Context7 found OpenSeesPy 3.8.0.0 listed for Python 3.12, consistent with the current headless dependency pin. Keep the existing environments for reproducibility. Actual Windows ETABS and XARA capabilities are still unverified. [OpenSeesPy release information](https://openseespydoc.readthedocs.io/en/latest/)

### 03–05 — Remaining execution evidence

- **Paper and workbook intake** is blocked for new adoption. The seven attachments contained six numbered instruction files and one changelog. No new papers or data workbooks were supplied, so zero papers were inspected in this intake and zero values were extracted or adopted. Resume with the original PDF or workbook for each proposed change and use the existing verified-values registry. [Literature intake and provenance](../00_THESIS_DELIVERY_INDEX.md#find-supporting-resources)
- **Direct Module 31 review** covered all 14 launcher lines and all 1,051 lines of the direct runner. Linked-package and native solver dependencies were sampled around the active handoff, and their full transitive review remains open. [Module 31 source coverage](../source/components/nonlinear_time_history/direct_existing_model.py.md#2026-12-09--module-31-review)
- **Thesis execution** remains software-only. Existing evidence of 97-node runs is diagnostic. The end-zone review documents 1,200 assignments in the inspected run and summarizes the archived solved ablation. Matching fingerprints are still needed before attributing those assignments to the rebuilt 768.045 kN case. [End zones and gravity load path](../validation/20261209_END_ZONES_AND_GRAVITY_LOAD_PATH_REVIEW.md) · [Stage-by-stage handoff](../00_THESIS_DELIVERY_INDEX.md#2026-12-09-execution-checkpoint) · [Engineering gates](../00_THESIS_ACCEPTANCE_GATES.md)
