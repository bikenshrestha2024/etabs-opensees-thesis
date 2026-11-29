# 17 — Full nonlinear history (unresolved first-step failure)

**Current launcher:** [`17_BUILDING_FULL_NONLINEAR.py`](../../17_BUILDING_FULL_NONLINEAR.py)  
**Previous launcher:** [`18_BUILDING_FULL_NONLINEAR.py`](../../18_BUILDING_FULL_NONLINEAR.py) (compatibility alias)

## Goal
Open the same exploratory nonlinear history GUI as [stage 15](15_BUILDING_NONLINEAR_TRIAL.md). It defaults to full record and allows short trials. This entry point delegates to Stage 15 and requires an explicit assembled-export selection before opening the GUI. It never automatically selects historical `Saved_Project_V156`; a historical export can still be selected intentionally. Cancelling closes the launcher. The close callback is registered on the containing Toplevel rather than the scrollable Frame.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `17_BUILDING_FULL_NONLINEAR.py` and run. Alternatively from the repository root invoke `python 17_BUILDING_FULL_NONLINEAR.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)
