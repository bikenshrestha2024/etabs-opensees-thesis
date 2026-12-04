# 17 — Full nonlinear history (unresolved first-step failure)

**Current launcher** [`27_BUILDING_NONLINEAR_TRIAL.py`](../../27_BUILDING_NONLINEAR_TRIAL.py)

**Historical names:** `17_BUILDING_FULL_NONLINEAR.py` and `18_BUILDING_FULL_NONLINEAR.py`. Both are accepted by `python tools/run_workflow.py OLD_FILENAME.py`.

## Goal
Open the [exploratory nonlinear history GUI](15_BUILDING_NONLINEAR_TRIAL.md). Select an assembled export and set the desired duration in the GUI. Check the selected model and its evidence before using a historical export. Cancelling the export selection closes the launcher.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `27_BUILDING_NONLINEAR_TRIAL.py` and run. From the repository root, invoke `python 27_BUILDING_NONLINEAR_TRIAL.py`.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)
