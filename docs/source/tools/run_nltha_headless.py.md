# run_nltha_headless.py — guarded headless NLTHA workflow

**Python source:** [tools/run_nltha_headless.py](../../../tools/run_nltha_headless.py)
**Current Git blob SHA:** eac830290220064f45cd76f9c5f0e446db39f712 (recompute with `git hash-object` after edits)
**Review status:** Source written; covered by `tests/test_run_nltha_headless.py` (11 tests). Container diagnostics only; no full-record run, no ETABS match.

## What it implements
Four subcommands around the existing runner `components.nonlinear_time_history.building_exploratory.run`; it adds no solver or material logic.
- `preflight FOLDER`: checks the NBC 105:2025 seismic-mass gate and the config-hash gate on a model folder before any solve. Exit code 2 when a gate fails; the message names the gate and the remedy.
- `rebuild SOURCE DEST`: copies a saved export to an empty new folder and calls `prepare_complete_export` there, then runs the preflight. The source is never modified. Policies already present in the folder's config are kept; missing ones take the assembler defaults, which are reported with their confirmation flags and are not confirmations.
- `plan CONFIG`: counts steps from the record length and dt and gives hours from a measured seconds-per-step.
- `run CONFIG`: preflight, a budget guard (refuses over 6 h unless `--allow-long`), a stub for a missing tkinter, the runner, then `Run_Manifest.json` (commit, versions, hashes, plan, status).

## Rules and limits
It does not change runner statuses, promote any gate or run THESIS_NLTHA intent. A passing preflight means only that the two source gates pass. The tkinter stub exists because the runner module imports tkinter at load; it is recorded in the manifest. Time estimates come from a lower-bound container measurement and differ on other machines.

## How to use
See `docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md`.
