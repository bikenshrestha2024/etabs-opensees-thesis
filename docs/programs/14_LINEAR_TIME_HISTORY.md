# 14 — Linear ground-motion analysis

**Current launcher:** [`24_LINEAR_TIME_HISTORY.py`](../../24_LINEAR_TIME_HISTORY.py)  
**Historical command:** `python tools/run_workflow.py 07_LINEAR_TIME_HISTORY.py` (compatibility dispatcher).

## Goal
Linear ground-motion analysis. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
Open `24_LINEAR_TIME_HISTORY.py` in Spyder or run `python 24_LINEAR_TIME_HISTORY.py` to open the same window used by the main workbench. To run a saved analysis configuration from the command line, pass `--run config.json`.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)
