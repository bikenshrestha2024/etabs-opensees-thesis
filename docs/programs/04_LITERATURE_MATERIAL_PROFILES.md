# 04 — Published specimen parameters

**Current launcher:** [`07_LITERATURE_MATERIAL_PROFILES.py`](../../07_LITERATURE_MATERIAL_PROFILES.py)  
**Historical command:** `python tools/run_workflow.py 15_LITERATURE_MATERIAL_PROFILES.py` (compatibility dispatcher).

## Goal
Published specimen parameters. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `07_LITERATURE_MATERIAL_PROFILES.py` and run. Alternatively from the repository root invoke `python 07_LITERATURE_MATERIAL_PROFILES.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-12-05 — provenance and export review

Module 07 uses the shared material catalog owner and the Module 06 native component-study runner. Effective wall inputs and exported native commands are reconciled, including the separate OpenSees transition metadata. A modified value is not an exact published value merely because its card still contains a citation. Export creates a fresh bundle containing the original card, provenance CSV, material-definition Python and basis Markdown. Existing bundles are not overwritten. This is a literature/reference workbench, not project-calibrated building material assignment. See [source guide](../source/components/validation/material_catalog.py.md).

## Export location and completion

Module 07 uses the selected export's material-lab diagnostics folder. It stages the four reference files and publishes the checksum manifest last. A failed export reports the error in the window before any native run starts. A successful export records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. Later study results carry their own status. [Material catalog and bundle files](../../Material_Catalog/README.md)

The V159 archive audit reconnects the saved profile studies to their centralized Excel workbooks. It records the PEER SteelMPF nonfinite history and the PEER E-SFI partial failure separately from the status reported by each saved worker. [V159 archive audit](../source/tools/audit_material_profile_archive.py.md)
