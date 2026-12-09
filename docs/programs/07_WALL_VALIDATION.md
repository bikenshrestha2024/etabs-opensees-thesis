# 07 — Shear wall numerical and experimental checks

**Current launcher:** [`12_WALL_VALIDATION.py`](../../12_WALL_VALIDATION.py)  
**Historical command:** `python tools/run_workflow.py 10_WALL_VALIDATION.py` (compatibility dispatcher).

## Goal
Shear wall numerical and experimental checks. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `12_WALL_VALIDATION.py` and run. Alternatively from the repository root invoke `python 12_WALL_VALIDATION.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## Diagnostic execution and evidence (2026-12-04)

Launcher `12_WALL_VALIDATION.py` (historical Stage 07) opens the existing isolated wall-validation GUI. For a local CLI run use `python components/validation/wall_validation.py --route kolozvari2023` or `--route lu2015`; add `--full-lu-cyclic` for the full prescribed Lu protocol. A failed route now produces a nonzero standalone CLI exit. A zero exit denotes numerical diagnostics only, never specimen or project acceptance. The GUI displays a bounded log tail; the complete log remains local. No project boundary confinement is inferred. See [implementation guide](../source/components/validation/wall_validation.py.md).

The Lu route checks bundled specimen inputs before solving. Check the manifest
digest in the run JSON when comparing saved reports across checkouts. A missing
or changed reference curve suppresses the overlay while retaining the diagnostic
response. Use the complete source bundle when copying an active runtime.
[Specimen source and output guide](../../wall_validation_sources/README.md)

## Managed wall diagnostics

New GUI and default CLI runs use `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WALL_VALIDATION/` under the workbench checkout. To use another existing output owner, pass `--project <folder>` to the CLI. A new case contains `01_LOGS/run.log`, the JSON report, matrix and numerical histories in `02_RESULTS`, and `04_FIGURES/wall_diagnostics.png`. The manifest records failed or interrupted attempts alongside the per-route report. The GUI can still display the historical report before starting a new run. Use `--output <fresh-folder>` when a downstream caller needs the flat layout.

Diagnostic figures label failed routes, their saved partial response and its sample count, and any route omitted from the run. The full-protocol Lu archive contains 796 finite samples from a failed cyclic attempt. Its audit can publish the archived files and a separate status report under the standard diagnostics layout. [Lu wall archive audit](../source/tools/audit_lu_wall_archive.py.md)

Use **Open saved report** to select a flat historical folder, a managed run, or its `02_RESULTS` folder. The audit for `Wall_Validation_Results` verifies the saved 10-sample E-SFI and 41-sample Lu smoke histories and can copy them into a standard diagnostics case. [Wall results archive audit](../source/tools/audit_wall_results_archive.py.md)

The [archived V147 script](../../Verification_V147/test_wall147.py) checked adapter inputs with a fake solver API, opened the then-current Tk window, and copied a local runtime. The exact V147 runtime and GUI evidence are unavailable here. Current Linux OpenSeesPy replay reproduced the E-SFI history byte for byte. The short Lu route returned `-3` during gravity before and after the output change on this build. [V147 findings](../../engineering/agent_edits/2026-12-08/v147-managed-wall-outputs.json)
