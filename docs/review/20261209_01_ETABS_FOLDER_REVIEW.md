# 2026-12-09 — Folder review 2: `01_ETABS/` (static review only)

Baseline: `7958cf9` (main). Session mode: SOFTWARE_ONLY (Linux sandbox; no ETABS, no OpenSeesPy). No native run, no physics or code change.

## Coverage ledger
| Item | Count |
|---|---|
| Tracked files under `01_ETABS/` | 1 / 1 inventoried, 1 / 1 opened (all 24 lines of `README.md`) |
| Links in the README resolved | 11 / 11 targets exist |
| Tests run | `tests/test_nltha_stage38_navigation.py`, `tests/test_engineering_qa_navigation.py`: 8 passed, 32 subtests passed |
| Audit | `--strict-numbering --strict-navigation --fail-on-missing-canonical`: exit 0, 992 active modules, 0 missing canonical, 0 missing source guides, 0 syntax errors |

## Findings
- **E1 (fixed, docs only).** The README used the historical label "Stage 38" for the direct existing NLTHA hand-off. The launcher is now `31_DIRECT_EXISTING_NLTHA.py` (stable ID `direct_existing_nltha`). Program guide filenames still carry the old number (`docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md`; `31_` there is a different guide). Added a numbering note; the links stay valid. Many other files (`REVIEW_MAIN/`, `03_INTEGRATION/README.md`, `docs/NLTHA_READINESS_WORKFLOW.md`, several `agent_edits` entries) use the same "Stage 38" label; they are listed for a later pass, not edited now.
- **E2 (erratum to folder review 1).** That register called 73 root `.py` files "versioned". Re-measured at this commit: 73 root `.py` files are not numbered launchers, and 65 of those carry `_V###` in the name. The other 8 include `conftest.py`, `extract_torsion_data.py` and `torsion_check.py`. The R2 plan is unchanged; the count is 65.
- **E3 (confirmed).** `ENGINEERING_GATES.md`, `05_AI_TOKEN_SAVING/` and `07_REVIEW_MAIN/` exist under those exact names (the last two as root directories).
- **E4 (open, needs the user).** Whether the 97-node and 1,200 rigid-end-zone figures are still current. They appear only in older review and status files (for example `docs/nbc105/STATUS_REGISTER_20261201.md`, `docs/source/components/model/rigid_end_zones.py.md`). Not verified against the current model.
- **E5 (observation).** The README import boundary says an OpenSees solver module must not import the ETABS adapter. Not checked by an import-graph test in this session; belongs to the `components/` review.

## Not done, and why
- Prompt 03 needs the papers attached as PDFs or workbooks. None were attached in this session (only the prompt files), so the paper cycle did not start.
- Prompt 05 stages S0 and S2–S11 need the Windows host, ETABS and OpenSeesPy: NOT RUN. `import openseespy` fails in this sandbox.
- Prompt 04 (deep review of `31_DIRECT_EXISTING_NLTHA.py`) and prompt 01 Steps 3–4 (import graph, output-writer check) are separate bounded sessions.

## Four verdicts
1. Software: navigation tests and strict audit pass at the base SHA.
2. Numerical: not applicable (docs only).
3. Native: NOT RUN.
4. Engineering acceptance: unchanged; no gate touched. The 768.045 kN residual, the first-step wall failure and the full-duration NLTHA remain open.

## Next single action
Build the import graph for `OpenSees_Analysis_Stack_V108/V110` and `NBC105_Analysis_Settings_V108/V109` (prompt 01, Step 3.1), then review `02_OPENSEES/`.
