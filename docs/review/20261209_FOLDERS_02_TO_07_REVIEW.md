# 2026-12-09 — Folder reviews 3–8: `02_OPENSEES/`, `03_INTEGRATION/`, `04_PYTHON/`, `05_AI_TOKEN_SAVING/`, `06_RESEARCH/`, `07_REVIEW_MAIN/` (static)

Base: `908cec8` (main). SOFTWARE_ONLY. Small-folder rule applied: six folders holding 7 tracked files in total were reviewed in one session. Folder names are unchanged.

## Coverage ledger
| Folder | Tracked files | Opened | Links resolved | Result |
|---|---|---|---|---|
| `02_OPENSEES/` | 1 | 1/1 (43 lines) | 12/12 | Already uses "Module 31"; no change |
| `03_INTEGRATION/` | 1 | 1/1 (26 lines) | 9/9 | "Stage 38" label annotated (fix below) |
| `04_PYTHON/` | 1 | 1/1 (24 lines) | 8/8 | Links verified only; prose not otherwise checked |
| `05_AI_TOKEN_SAVING/` | 1 | 1/1 (19 lines) | 8/8 | Links verified; content consistent with `AGENTS.md` pointers |
| `06_RESEARCH/` | 1 | 1/1 (15 lines) | 7/7 | Links verified only |
| `07_REVIEW_MAIN/` | 2 | 2/2 (75 + 42 lines) | 28/28 | Load-case guide matches the physical-model contract (gravity 1.0D+1.0L; seismic weight per Table 5-1; the two totals are different cases) |
Total: 7/7 files opened, 73/73 relative links resolve. `04_PYTHON/` and `06_RESEARCH/` were checked for links and stale-term hits only, not read line by line for engineering content.

## Findings
- **F1 (fixed, docs only).** `03_INTEGRATION/README.md` used the historical "Stage 38" label without naming the launcher (now `31_DIRECT_EXISTING_NLTHA.py`). Added a pointer to the note already in `01_ETABS/README.md`.
- **F2 (resolved question from prompt 02).** Token-saving skill names: `.claude/skills/token-saving` (Claude) and `.agents/skills/token-efficient-thesis` (cross-agent) both exist. They are platform copies, not a conflict; prompts must name the one for the tool in use. I did not compare their contents.
- **F3 (user decision recorded).** The 32-support model is primary, the extra 44 points are shear-wall mesh points, and the 97-node variant (32 supports plus continuous nodes along the central core shear wall) is diagnostic only. The 1,200 rigid-end-zone figure remains unconfirmed; it stays labelled historical.
- **F4 (observation).** The remaining historical "Stage NN" labels across `REVIEW_MAIN/`, `docs/NLTHA_READINESS_WORKFLOW.md`, `docs/00_REPOSITORY_ORGANIZATION.md` and older `agent_edits` entries are left unchanged; evidence keeps its original wording.

## Verdicts
Software: strict audit and navigation tests pass (see commit). Numerical, native: not applicable / not run. Engineering acceptance: unchanged; no gate touched.

## Next single action
Review `components/` (writers versus the shared stage-path helper, import boundary ETABS adapter versus OpenSees modules), in bounded slices.
