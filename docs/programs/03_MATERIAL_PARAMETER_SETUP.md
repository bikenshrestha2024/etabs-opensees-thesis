# 03 — Material parameter configuration

**Current launcher:** [`06_MATERIAL_PARAMETER_SETUP.py`](../../06_MATERIAL_PARAMETER_SETUP.py)  
**Historical command:** `python tools/run_workflow.py 14_MATERIAL_PARAMETER_SETUP.py` (compatibility dispatcher).

## Goal
Material parameter configuration. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `06_MATERIAL_PARAMETER_SETUP.py` and run. Alternatively from the repository root invoke `python 06_MATERIAL_PARAMETER_SETUP.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-12-05 — material setup integrity review

The owner remains `components/validation/parameter_studies.py` for component cards and study outputs, with `parameter_gui.py` as GUI entry. Numeric cards and ordered response schemas are checked; training fits retain original source metadata and cannot claim independent validation. A failed optimizer does not publish a completed study. Workbook output streams rows without changing the response units or parameter defaults. See the [implementation guide](../source/components/validation/parameter_studies.py.md). No actual project concrete/reinforcement, wall confinement or device calibration is established by the component UI.
