# 06 — Materials, FVD and BRB benchmark tests

**Current launcher:** [`10_MATERIAL_DEVICE_VALIDATION.py`](../../10_MATERIAL_DEVICE_VALIDATION.py)  
**Historical command:** `python tools/run_workflow.py 11_MATERIAL_DEVICE_VALIDATION.py` (compatibility dispatcher).

## Goal
Materials, FVD and BRB benchmark tests. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `10_MATERIAL_DEVICE_VALIDATION.py` and run. Alternatively from the repository root invoke `python 10_MATERIAL_DEVICE_VALIDATION.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## New and saved results

The GUI opens [the historical V149 evidence](../../Material_Validation_Results_V149/README.md) by default. **Run all native diagnostics** creates a fresh run under the selected export's `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MATERIAL_DEVICE_VALIDATION/`. In standalone mode the diagnostics root is under the repository. Select a saved run root or its `02_RESULTS` folder to reopen it.

```sh
python -m components.validation.visual_materials --project /path/to/export --walls
```

Omit `--project` for a standalone run. `--output` still accepts an explicit fresh directory and writes the existing V149 filenames there. The runner refuses reused or linked output directories. A failed or partial numerical run exits `1`; when a report could be written, it retains the individual case outcomes. The case manifest tracks execution separately from engineering acceptance.

The GUI captures native process output under `01_LOGS/`. New measured overlays and metrics are saved under a separate `MATERIAL_REFERENCE_COMPARISON` run in `05_COMPARISONS/`. Wall playback reads the saved CSV in memory. The saved validation files remain available at their original paths.

The `Verification_V150` audit checks the saved material and wall diagnostics and can publish a managed copy that this GUI can open. Its report retains the short E-SFI and Lu results and the original SFI gravity failure. [V150 archive audit](../source/tools/audit_material_validation_archive.py.md)
