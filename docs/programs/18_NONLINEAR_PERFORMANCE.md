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
The demand CSV supplies the pair, orientation, completion status, model hash, metric value, unit and result path. The assessor opens the reviewed-model suite summary and its matching history CSV and metadata. It checks the pair, orientation, model digest, limit state and saved completion gate, then streams the accepted states through the shared history validator. The saved integration step must satisfy the tighter NBC 105:2025 §9.3.2.4 bound calculated from the reported modal periods for both axes and the record digitization interval. The assessor checks every accepted increment from the gravity-frozen clock and reconciles the count and time bounds with the saved gate. Missing fields, duplicate JSON keys, malformed CSV and unnamed response columns leave the assessment incomplete. Preserve legacy results as historical evidence. Open the reviewed-model summary to assess completed cases. The demand CSV's submitted metric still requires reconciliation with the actual recorder or component evidence before engineering use.

Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)
