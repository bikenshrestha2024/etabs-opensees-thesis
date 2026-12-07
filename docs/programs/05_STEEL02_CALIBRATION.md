# 05 — Steel02 experimental calibration

**Current launcher:** [`08_STEEL02_CALIBRATION.py`](../../08_STEEL02_CALIBRATION.py)  
**Historical command:** `python tools/run_workflow.py 13_STEEL02_CALIBRATION.py` (compatibility dispatcher).

## Goal
Steel02 experimental calibration. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `08_STEEL02_CALIBRATION.py` and run. Alternatively from the repository root invoke `python 08_STEEL02_CALIBRATION.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-12-05 — source-bound coupon workflow

This specific module uses the bundled SimCenter single coupon, not an arbitrary ETABS export or project reinforcement test. The CLI is `python Calibration_Steel02/01_CALIBRATE_STEEL02.py --output <fresh-directory>`; omitting the argument creates a fresh run under `09_SOFTWARE_DIAGNOSTICS/RUNS/MATERIAL_LAB/steel02_calibration/` at the repository root. The historical bundled results are read-only evidence. Seven parameters are fitted on 256 ordered samples; 86 stresses are held out from fitting and evaluated by the complete causal history. The source identity, optimizer attempts, full comparison, native curve and application card are preserved. No grade equivalence or project transfer approval follows. See [calibration guide](../../Calibration_Steel02/README.md).
