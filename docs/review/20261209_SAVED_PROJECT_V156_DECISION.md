# Saved_Project_V156 decision, 2026-12-09

Decision: **Keep the folder as it is and enforce read-only.** The earlier suggestion to trim it (keep only what tests read, archive the rest) is withdrawn.

## Why trimming was the wrong call
- The repo already classes it `IMMUTABLE_HISTORICAL_PROJECT` (`tools/build_json_documentation.py`), and `tools/audit_stage_output_migration.py` refuses to write into it.
- `tests/test_wall_boundary_mapping.py` pins the SHA-256 of `OpenSees_Complete_Model_Data_V118.json` (about 44 MB), so that file cannot be shrunk.
- `docs/validation/20261208_SAVED_PROJECT_V156_OUTPUT_REVIEW.md` cites its 504 tracked files, and 60+ documents and evidence records reference the folder.
- `MANIFEST_V167.json` lists 530 entries for it.
- Also used: `tests/test_nltha_stale_runtime.py`, `tests/verify_exploratory_options.py`, `.github/workflows/tests.yml` path triggers.
Removing 419 runtime files would break provenance the project has declared fixed. The 91 MB is the price of that provenance.

## What was done instead
PR #655 adds `tests/test_saved_project_v156_frozen_20261209.py` with a recorded SHA-256 baseline of all 504 files (`tests/fixtures/saved_project_v156_frozen_sha256.json`). A content edit, an added file or a removed file fails; a line-ending-only change does not, so Windows and Linux checkouts agree. To change the snapshot on purpose, regenerate the baseline in the same PR and say why.

## Findings recorded (open, none is acceptance)
1. **The V167 manifest is not a usable integrity gate for this folder.** Of 530 entries: 26 are the workbooks now under `excel/historical/Saved_Project_V156/` (missing here, as the output review says); of the 504 present, 66 match byte for byte, 398 match only after CRLF to LF conversion (the manifest holds Windows bytes), and **40 differ in content by exactly one byte each** (26 `.py`, 10 `.md`, 2 `.txt`, 1 `.at2`, 1 `.json`). Line endings, a trailing newline and a BOM were ruled out. The cause could not be found because this clone is shallow (its root commit is #641). Needs a full-history check on the Windows machine: `git log --follow` on one of them, for example `OpenSees_Runtime_V118/CHANGES_V131.md`.
2. **The stored model data is an earlier code state.** `OpenSees_Complete_Model_Data_V118.json` has 97 support entries and active seismic weight 284524.34 kN; running current `prepare_complete_export` on the same recorded audit inputs gives 76 mapped base nodes (32 physical supports plus 44 shear-wall mesh points) and 284719.59 kN (+195.24 kN). Total downward load matches (286447.78893 kN). Both are software assembly values, not reactions and not native acceptance. See PR #654 and `engineering/agent_edits/20261209_characterize_prepare_complete_export.md`.

## Not done
No linter was added (recommendation 5): `pip install` of one is refused in this session, so a CI rule set could not be tried before proposing it. `build_complete_model` and `convert_model` still have no characterization tests because they need openseespy and ETABS COM.
