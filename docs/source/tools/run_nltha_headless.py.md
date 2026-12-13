# run_nltha_headless.py — guarded headless NLTHA workflow

**Python source:** [tools/run_nltha_headless.py](../../../tools/run_nltha_headless.py)
**Current Git blob SHA:** fa91410e31a1b872b6266b6c5948f251b9528057 (recompute with `git hash-object` after edits)
**Review status:** Covered by `tests/test_run_nltha_headless.py`. Native full-record and ETABS-equivalence checks are outside these software tests.

## What it implements
Five subcommands wrap `components.nonlinear_time_history.building_exploratory.run`.
- `preflight FOLDER`: checks the NBC 105:2025 seismic-mass gate and the config-hash gate on a model folder before any solve. Exit code 2 when a gate fails; the message names the gate and the remedy.
- `rebuild SOURCE DEST`: copies a saved export to an empty new folder and calls `prepare_complete_export` there, then runs the preflight. The source is never modified. Policies already present in the folder's config are kept; missing ones take the assembler defaults, which are reported with their confirmation flags and are not confirmations.
- `plan CONFIG`: counts steps from the record length and dt and gives hours from a measured seconds-per-step.
- `run CONFIG`: preflight, a budget guard (refuses over 6 h unless `--allow-long`), a stub for a missing tkinter, the runner, then `Run_Manifest.json` (commit, versions, hashes, plan, status).
- `batch CONFIG [CONFIG ...]`: bounded parallel execution of independent managed `run` jobs with a batch manifest.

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

## Parallel batches

```powershell
python tools/run_nltha_headless.py batch config-xy.json config-yx.json --output-root EXPORT --workers 2
```

Pass one config per independent job. For simultaneous execution of separate XY
and YX analyses, use two configs with `orientations` set to `["XY"]` and
`["YX"]` respectively, keeping each config's original A/B motion pair. A single
config with both orientations runs them in its existing order within one
worker. Each child process builds and preloads its own model. The default is
one worker. Choose a worker count that fits available memory. `--max-hours`,
`--seconds-per-step` and `--allow-long` apply to each job individually. The
process-per-job design follows the scheduling pattern in [RCMRF multi-stripe analysis](https://github.com/davitshahnazaryan3/RCMRF/blob/main/analysis/multiStripeAnalysis.py#L183-L201).

The CLI prints the location of `02_RESULTS/Batch_Manifest.json` under
`09_SOFTWARE_DIAGNOSTICS/RUNS/AS_CONFIGURED/HEADLESS_NLTHA_BATCH/<run-id>/` at
startup. The manifest preserves input order and records the worker exit code,
the job log and links to the standard managed run and its receipt when
available. Review the individual case manifests and `Run_Manifest.json` files
for solver and orientation evidence. A gate refusal appears in the job log
before any solver run is reserved. An abrupt process exit leaves the log and
marks an already-started managed run failed. Other jobs continue.

The batch exits `0` when every job publishes either solver-only full-duration
evidence or a truncated diagnostic, `1` when any job fails or is incomplete,
and `130` on a keyboard interrupt. Batch completion describes execution and
publication. The individual orientation gates still apply to engineering review.

## Rules and limits
It does not change runner statuses, promote any gate or run THESIS_NLTHA intent. A passing preflight means only that the two source gates pass. The tkinter stub exists because the runner module imports tkinter at load; it is recorded in the manifest. Time estimates come from a lower-bound container measurement and differ on other machines.

## How to use
Use the [headless run templates and output instructions](../../../engineering/run_configs/README.md). See the [Kobe runbook](../../validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md) for the exploratory pipeline and earlier diagnostic evidence.
