# 08 — Component result inspection

**Current launcher:** [`14_COMPONENT_RESULTS.py`](../../14_COMPONENT_RESULTS.py)  
**Historical command:** `python tools/run_workflow.py 16_COMPONENT_RESULTS.py` (compatibility dispatcher).

## Goal
Component result inspection. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `14_COMPONENT_RESULTS.py` and run. Alternatively from the repository root invoke `python 14_COMPONENT_RESULTS.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## Integrated results route

Use `python Research_Components/01_RUN_COMPONENT_BASELINES.py --no-gui --project <export-folder>` for a managed baseline batch. Omit `--project` for a run under the complete checkout. Module 14 creates the same managed run and opens the results from the batch it starts. A batch exits `2` when any component fails and keeps each worker's actual exit code when available. Use `--output <fresh-run-directory>` to request the flat layout. The viewer accepts the managed run root, its `02_RESULTS` directory or a historical flat run. [Output layout](../source/components/validation/component_baselines.py.md) · [Folder findings](../../Research_Components/00_READ_FIRST.md)
