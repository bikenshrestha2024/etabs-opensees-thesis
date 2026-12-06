# 15 — Short nonlinear diagnostic trial

**Current launcher:** [`27_BUILDING_NONLINEAR_TRIAL.py`](../../27_BUILDING_NONLINEAR_TRIAL.py)  
**Historical command:** `python tools/run_workflow.py 08_BUILDING_NONLINEAR_TRIAL.py` (compatibility dispatcher).

## Goal
Open the exploratory nonlinear history GUI after explicitly selecting an assembled export. Cancelling the folder dialog closes the hidden root; closing the exploratory window closes the standalone launcher. Stage 17 and its legacy alias reuse this startup path. Set a positive trial duration before starting a short run. The GUI starts with a duration of zero, which requests the full record. The [triage program](21_NLTHA_TRIAGE.md) can prepare controlled ZERO/X/Y/XY short probes.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `27_BUILDING_NONLINEAR_TRIAL.py` and run. Alternatively from the repository root invoke `python 27_BUILDING_NONLINEAR_TRIAL.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## 2026-12-05 — recovered history numerical integrity (Module 27)

Before copying a saved orientation history or generating recovery plots and summary, reuse `verify_numeric_accepted_row` from the existing full-record gate to reject nonfinite values in every parsed numeric channel (including non-roof channels), not only `time_s`. Empty histories and non-increasing timestamps remain rejected. Valid finite response values, CSV input, postprocessing outputs and diagnostic status are unchanged. The recovery directory may already have been created, and earlier valid orientations may have been recovered before a later invalid one; this is not transactional multi-orientation publication. No solver, time-step, load, material or acceptance policy change. Regression: `tests/verify_v168_diagnostics.py`.
