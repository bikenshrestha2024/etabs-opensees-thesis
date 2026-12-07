# run_nltha_headless.py — guarded headless NLTHA workflow

**Python source:** [tools/run_nltha_headless.py](../../../tools/run_nltha_headless.py)
**Current Git blob SHA:** e202699db49332d16c825c12ddfbd112c9dfb573 (recompute with `git hash-object` after edits)
**Review status:** Covered by `tests/test_run_nltha_headless.py`. Native full-record and ETABS-equivalence checks are outside these software tests.

## What it implements
Four subcommands around the existing runner `components.nonlinear_time_history.building_exploratory.run`; it adds no solver or material logic.
- `preflight FOLDER`: checks the NBC 105:2025 seismic-mass gate and the config-hash gate on a model folder before any solve. Exit code 2 when a gate fails; the message names the gate and the remedy.
- `rebuild SOURCE DEST`: copies a saved export to an empty new folder and calls `prepare_complete_export` there, then runs the preflight. The source is never modified. Policies already present in the folder's config are kept; missing ones take the assembler defaults, which are reported with their confirmation flags and are not confirmations.
- `plan CONFIG`: counts steps from the record length and dt and gives hours from a measured seconds-per-step.
- `run CONFIG`: preflight, a budget guard (refuses over 6 h unless `--allow-long`), a stub for a missing tkinter, the runner, then `Run_Manifest.json` (commit, versions, hashes, plan, status).

The wrapper validates and reserves a fresh, unlinked output directory before
starting the runner. The manifest records the original run-config bytes and
the model-data bytes checked at preflight. The runner verifies that same
model-data hash during its normal handoff to the isolated model. A
user-provided expected hash must match. The manifest is written atomically
after the solver call, including when the call raises.

## Rules and limits
It does not change runner statuses, promote any gate or run THESIS_NLTHA intent. A passing preflight means only that the two source gates pass. The tkinter stub exists because the runner module imports tkinter at load; it is recorded in the manifest. Time estimates come from a lower-bound container measurement and differ on other machines.

## How to use
See `docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md`.
