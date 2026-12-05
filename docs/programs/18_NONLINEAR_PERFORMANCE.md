# 18 — Performance criteria and results

**Current launcher:** [`32_NONLINEAR_PERFORMANCE.py`](../../32_NONLINEAR_PERFORMANCE.py)  
**Historical command:** `python tools/run_workflow.py 12_NONLINEAR_PERFORMANCE.py` (compatibility dispatcher).

## Goal
Performance criteria and results. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `32_NONLINEAR_PERFORMANCE.py` and run. Alternatively from the repository root invoke `python 32_NONLINEAR_PERFORMANCE.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
The demand CSV supplies the pair, orientation, completion status, model hash, metric value, unit and result path. The assessor opens the reviewed-model suite summary and its matching history CSV/metadata, checks pair/orientation, model digest, limit state and full-record evidence, then independently streams the accepted states through the shared post-start history validator. It requires the saved numerical completion gate and analysis/digitization time-step fields, checks every accepted increment from the gravity-frozen starting clock, and reconciles the recorded state count and time bounds with the saved gate. Incomplete or older evidence without the required gate is not evaluated; preserve it as historical evidence. The GUI does not directly import exploratory case summaries. The submitted metric value is still supplied by the demand CSV and must be separately reconciled with the actual recorder or component evidence before engineering use.

Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)
