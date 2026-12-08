# 11 — Modal ULS and SLS analysis

**Current launcher:** [`18_MODAL_ULS_SLS.py`](../../18_MODAL_ULS_SLS.py)  
**Historical command:** `python tools/run_workflow.py 04_MODAL_ULS_SLS.py` (compatibility dispatcher).

## Goal
Modal ULS and SLS analysis. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `18_MODAL_ULS_SLS.py` and run. Alternatively from the repository root invoke `python 18_MODAL_ULS_SLS.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-11-04 merged modal-stop status fix

The main GUI's case board already exposes **Stop selected batch**. The modal worker has now been corrected to preserve the explicit `CANCELLED` outcome after a terminated subprocess; the nonzero exit code due solely to operator cancellation is not labeled as a numerical eigenanalysis failure. Queued ULS/SLS states remain `NOT COMPLETED`. The current log is preserved; cancelled partial outputs must not be interpreted as a modal participation PASS. The current stop control terminates the active child Python process; it is not a numerical solver convergence solution. Test: `python tests/verify_modal_cancel_status.py`. Native Windows GUI usability remains to be verified locally.


## Mass-operator and modal evidence interpretation

The OpenSees source option `SOURCE_DISTRIBUTED` is multiple **nodal** mass assignments rather than a single floor mass; it is not an element consistent-mass matrix. `STORY_LUMPED_NBC` reallocates the source horizontal nodal mass to one center-of-mass-checked diaphragm master per story and explicitly assigns polar `J_z`, retaining vertical nodal mass. It is an alternate analytical idealization **not automatically approved by NBC 105:2025**. The project default remains distributed until exact ETABS modal/diaphragm equivalence is verified. See the [technical mass operator explanation](../engineering/MASS_SOURCE_DISTRIBUTED_VS_STORY_LUMPED_NBC.md), including equations, implementation owners and sensitivity comparison.

New modal runs use `04_MODAL/RUNS/<ULS or SLS>/<run ID>`. The manifest retains the full source case label and builder fingerprint. The modal viewer, period autofill, and ZIP export require a valid same-state `COMPLETED_SOLVER_ONLY` manifest for compact runs and earlier runs with a case manifest in this tree. Find the evidence ZIP and latest locator in `04_MODAL/07_EXPORT_ZIP`. A failed export keeps the previous locator available. Earlier nested cases retain their paths and historical results created before manifests remain readable. [Modal publication guide](../source/components/modal/gui_and_reports.py.md)

The operation-timing workbook records the model build and gravity preload, eigensolver, modal mass properties, mode-shape export, plot and workbook creation, and ZIP publication. The GUI also times the entire child process and records its exit or cancellation. [Timing guide](00_PROGRAM_INDEX.md)

An isolated Windows run of the saved 40-mode ULS case reproduced all recorded periods and both horizontal mass participation values. Model build and gravity preload took 87.7 s, the eigensolver 13.9 s, and plot and workbook export 1.1 s. Republishing identical evidence returned the original short-path ZIP. This run verified timing and publication with the saved model settings. Native ETABS modal acceptance remains open.

## Export a saved comparison

Open the ULS/SLS comparison tab or side-by-side chart, then select **Export comparison PNG**. Opening either view reads saved evidence without writing files. Each export creates a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MODAL_COMPARISON/` case under the selected project. The PNG is in `04_FIGURES`, and `02_RESULTS/Modal_Comparison.json` records the source JSON paths and SHA-256 hashes plus any missing state. If a saved file changes after viewing, reopen the comparison before exporting. A single saved state remains exportable with the missing state recorded. Both empty states leave the export disabled.

The preserved [V146 harness](../../Verification_V146/test_v146.py) checked import-view placement, the modal comparison tab and directional period autofill on its original Windows runtime. Its [release notes](../../archive/previous_versions/RELEASE_NOTES/RELEASE_NOTES_V146.md) label the saved periods as unverified elastic starting references. The checkout lacks the exact V146 runtime, original saved modal results and any exported V146 comparison figure. The current export tests use saved-result fixtures to validate routing and publication. [V146 folder findings](../../engineering/agent_edits/2026-12-08/v146-modal-comparison-outputs.json)

The V160 archive audit preserves the three sparse modal logs and distinguishes the two frozen gravity checkpoints from the standalone native log. Its published case is historical diagnostic evidence and contains no per-mode result files. [V160 archive audit](../source/tools/audit_sparse_modal_archive.py.md)


## 2026-12-05 — mode-shape evidence integrity

The saved mode-shape CSV rejects inconsistent eigenvalue/period cardinality and nonfinite eigenvector ordinates before publication. Positive finite mode scalars are prepared once per mode; normalization and source values remain unchanged. See [modal source guide](../source/components/modal/analysis.py.md). This check does not establish native period, mode-shape, mass-matrix or NBC 105 acceptance. Keep ULS/SLS independent, source-distributed mass as the default, 32 physical foundations distinct from mapped mesh points, and full gravity separate from the seismic weight source.
