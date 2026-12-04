# 02 — Input and export reconciliation

**Current launcher:** [`02_INPUT_READINESS.py`](../../02_INPUT_READINESS.py)  
**Previous launcher:** [`02_MODEL_INPUTS_AND_READINESS.py`](../../02_MODEL_INPUTS_AND_READINESS.py) (compatibility alias)

## Goal
Input and export reconciliation. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `02_INPUT_READINESS.py` and run. Alternatively from the repository root invoke `python 02_INPUT_READINESS.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## Current readiness snapshot

Select an existing local model export and refresh. Export inventory + steps now writes the same nine evidence-status rows displayed in the workbench, with an explicit unverified engineering status, under the owning export's `01_ETABS_EXPORT/00_MANIFEST/INPUT_READINESS`. Missing directories and unsafe linked selections are refused; cancelling Browse does not change the selected project. Reports may contain private model paths; do not upload them. No structural acceptance is inferred. See [source guide](../source/OpenSees_Workflow_V144.py.md).
