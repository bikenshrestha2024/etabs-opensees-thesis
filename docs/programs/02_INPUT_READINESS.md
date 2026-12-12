# 02 — Input and export reconciliation

**Current launcher:** [`02_INPUT_READINESS.py`](../../02_INPUT_READINESS.py)  
**Historical command:** `python tools/run_workflow.py 02_MODEL_INPUTS_AND_READINESS.py` (compatibility dispatcher).

## Goal
Input and export reconciliation. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `02_INPUT_READINESS.py` and run. Alternatively from the repository root invoke `python 02_INPUT_READINESS.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## Selection-bound evidence snapshot

Select an existing local export directory. Refresh clears stale status and obtains the nine advisory evidence rows and factual inventory together. Export writes those same rows and `engineering_acceptance=NOT_VERIFIED` under the owning export's `01_ETABS_EXPORT/00_MANIFEST/INPUT_READINESS`. Linked paths and nonfinite JSON are refused; cancelling Browse preserves selection. The separate registry-driven launcher index remains navigation only. Reports can contain private paths; keep them local. See [source guide](../source/OpenSees_Workflow_V144.py.md).


## Background refresh

Select an export or press Refresh available data to begin a read-only background scan. The displayed evidence is cleared immediately on selection change. Export displayed inventory becomes available after the current scan completes and saves that exact advisory snapshot; refresh before export if source files changed. No analysis or engineering approval is performed.

**Export all to Excel** saves the same snapshot as an `.xlsx` in
`01_ETABS_EXPORT/00_MANIFEST/INPUT_READINESS`. The workbook includes Evidence
checks, Launcher index, Available values, and Obtain missing values. Available
values use JSON pointers for nested fields. Join successive parts for long
text. For entries marked `str (JSON escaped)`, decode the joined text as a
JSON string to recover characters Excel cannot store in XML. The JSON
inventory export remains available.

**Studio workbench** opens Module 37 with the selected export. Its two Studio
editions and all numbered operations use the same saved-case selection.
[Module 37 and both Studio editions](OPENSEES_STUDIO.md)
