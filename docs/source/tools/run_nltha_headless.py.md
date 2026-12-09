# run_nltha_headless.py — guarded headless NLTHA workflow

**Python source:** [tools/run_nltha_headless.py](../../../tools/run_nltha_headless.py)
**Current Git blob SHA:** ab06ea0cebcf56dd457d3b46b358c70291fade17 (recompute with `git hash-object` after edits)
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

`run CONFIG --output-root EXPORT` creates a unique managed diagnostics run
after preflight and the cost guard pass. The wrapper sends the exploratory
runner to `02_RESULTS` and saves `Run_Manifest.json` there. It records solver
status in `00_INPUT_SOURCE/CASE_MANIFEST.json`. The matching returned orientation
gates distinguish truncated trials and full-record solver-only completion.
Missing orientation evidence stays `INCOMPLETE`. With no `--output-root`, the
explicit standalone `output_dir` and its receipt path remain supported.

## Rules and limits
It does not change runner statuses, promote any gate or run THESIS_NLTHA intent. A passing preflight means only that the two source gates pass. The tkinter stub exists because the runner module imports tkinter at load; it is recorded in the manifest. Time estimates come from a lower-bound container measurement and differ on other machines.

## How to use
Use the [headless run templates and output instructions](../../../engineering/run_configs/README.md). See the [Kobe runbook](../../validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md) for the exploratory pipeline and earlier diagnostic evidence.
