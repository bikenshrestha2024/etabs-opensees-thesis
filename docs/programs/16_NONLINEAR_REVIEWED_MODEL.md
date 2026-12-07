# 16 — Reviewed nonlinear building model

**Current launcher:** [`28_NONLINEAR_REVIEWED_MODEL.py`](../../28_NONLINEAR_REVIEWED_MODEL.py)  
**Historical command:** `python tools/run_workflow.py 09_NONLINEAR_REVIEWED_MODEL.py` (compatibility dispatcher).

## Goal
Reviewed nonlinear building model. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `28_NONLINEAR_REVIEWED_MODEL.py` and run. Alternatively from the repository root invoke `python 28_NONLINEAR_REVIEWED_MODEL.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

For canonical runs, `03_EXCEL/NBC105_Nonlinear_Time_History_V116.xlsx` is the workbook for the summary in `02_RESULTS`. The saved-results viewer verifies its SHA-256 before opening it. If publication fails, the summary carries an output warning and the accepted CSV histories remain available. Historical and standalone exports retain their existing lookup beside the summary. [Workbook publication guide](../source/components/nonlinear_time_history/runner_and_gui.py.md#saved-workbook-publication)

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## 2026-12-05 — trial duration input integrity

Reject JSON Boolean durations in both the reviewed output-scope selector and the analyzed-duration calculator; normalize oversized-integer conversion errors to ValueError. Retain numeric-string compatibility, zero as full record, positive trial capping, and the existing scope-only blank/None convention. The duration equations, full-record classification tolerance, motion handling and readiness requirements are unchanged. This is software validation, not a native convergence result. Regression: `tests/verify_v134.py` and `tests/test_nltha_readiness_dialog_and_scope_20261122.py`.


## NLTHA execution ownership and consolidation boundary

Current numbered entry points: 25 traces failed elements; 26 generates and reviews isolation probes; 27 launches the exploratory GUI; 28 runs the readiness-gated reviewed model-script route; 29 audits Soil C inputs; 30 generates the batch configuration matrix without solving; 31 executes existing exported-model cases using `building_exploratory.run`; 32–34 assess and compare saved evidence. Modules 27 and 31 share the exploratory building implementation, while Module 28 uses the separate `_run_analysis` route in `runner_and_gui.py`. The exploratory runner also uses the reviewed module's shared nonlinear interval stepper. These are not ten independent solvers.

Recommended migration (not implemented): one user-facing workbench and one common execution engine with explicit diagnostic, short-trial, sensitivity, full-record research, reviewed production and batch modes. Keep existing launchers and historical aliases during migration. Before merging either model execution pathway, demonstrate matched model identity, gravity state, mass, constraints, damping, excitation, accepted clocks, response channels, failure evidence and readiness/code gates on identical source cases. Do not redirect reviewed execution to an exploratory route merely to achieve convergence; do not promote exploratory completion to engineering acceptance. Retain preflight, triage, scheduling and independent assessment as separate responsibilities, not competing engines.
