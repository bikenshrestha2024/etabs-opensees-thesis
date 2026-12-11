# build_nltha_vv_register.py — NLTHA step-by-step V&V register generator

**Python source:** [tools/build_nltha_vv_register.py](../../../tools/build_nltha_vv_register.py)
**Current Git blob SHA:** 8e60eacaa9f3c84e1305984bd298db759cfd53a1 (recompute with `git hash-object` after edits)
**Review status:** Source written and covered by `tests/test_nltha_vv_register.py`. Container run only; no native building run.

## What it implements
A declarative table of 12 NLTHA steps (S01 source hand-off to S12 acceptance). Each step lists its modules, covering tests, NBC 105:2025 clauses, indexed literature (title, authors and DOI read from `LITERATURE/MASTER_LITERATURE_INDEX.csv`), the highest gate the repo can show (`SOURCE_CHECKED` for all), what was verified, open items, the next verification step and a blocker class (`WINDOWS_RUN`, `USER_DATA`, `USER_DECISION`). It writes `docs/validation/20261202_NLTHA_VV_REGISTER.{md,json}`. With `--run` it executes each step's tests and records counts, skip reasons, commit and versions in `docs/validation/20261202_NLTHA_VV_RUN_EVIDENCE.json`.

## Rules the tests enforce
Every named module, test and literature ID exists; the gate vocabulary is not merged and no step exceeds `SOURCE_CHECKED`; every module in `components/nonlinear_time_history/` belongs to a step or is declared unmapped with a reason (so a new module cannot be added silently); the committed register equals the generator output; the recorded run covers all 12 steps with passes greater than zero.

## Known limits
The run evidence is container unit tests. Skipped tests (tkinter-dependent GUI tests) are listed and are not counted as passes. Parsing uses the last pytest summary line because OpenSeesPy prints `Process 0 Terminating` after it. Literature roles are paraphrased statements of what a source supports, not proof for this building. The register does not replace `docs/00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md`, `docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md` or `docs/validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md`.

## How to use
`python tools/build_nltha_vv_register.py` regenerates the register. Add `--run` after changing a mapped module, then commit the register and the run evidence together. To add a step's test or module, edit the `STEPS` table.

Step S09 includes the exploratory run tab and its configuration and command tests. The recorded run evidence refers to the commit named in the evidence file. [Run tab guide](../components/nonlinear_time_history/headless_run_tab.py.md)
