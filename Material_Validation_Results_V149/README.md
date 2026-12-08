# Saved material and device diagnostics

This archive contains the V149 Concrete01 and Steel02 coupon examples, the FVD Maxwell checks, the idealized BRB core run, and the wall patches. Start with [the saved report](Validation_Report_V149.json) for the parameters, units and per-case numerical status. The original SFI wall patch records a gravity failure. The [wall diagnostics](Walls/wall_validation.json) describe the separate E-SFI and Lu patches. These files record historical numerical evidence. Project calibration and engineering acceptance remain unverified.

Open this folder with **Open saved run folder** in [Module 10](../docs/programs/06_MATERIAL_DEVICE_VALIDATION.md). The viewer reads the saved reports and curves. Wall playback runs from the saved history in memory, and new measured comparisons go to a separate diagnostics run.

New tests use `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MATERIAL_DEVICE_VALIDATION/<run-id>/` under the selected project export or standalone repository. The existing filenames, including `Validation_Report_V149.json`, are under `02_RESULTS/`. Inspect `00_INPUT_SOURCE/CASE_MANIFEST.json` for the run status and `01_LOGS/Native_Run.log` for output captured by the GUI. The CLI prints the result path. [Run and output guide](../docs/programs/06_MATERIAL_DEVICE_VALIDATION.md)
