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
