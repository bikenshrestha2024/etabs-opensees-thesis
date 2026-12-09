# 14 — Linear ground-motion analysis

**Current launcher:** [`24_LINEAR_TIME_HISTORY.py`](../../24_LINEAR_TIME_HISTORY.py)  
**Historical command:** `python tools/run_workflow.py 07_LINEAR_TIME_HISTORY.py` (compatibility dispatcher).

## Goal
Linear ground-motion analysis. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
Open `24_LINEAR_TIME_HISTORY.py` in Spyder or run `python 24_LINEAR_TIME_HISTORY.py` to open the same window used by the main workbench. To run a saved analysis configuration from the command line, pass `--run config.json`.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

**Export review evidence ZIP** collects the selected canonical run's input records, logs, saved responses and reports. Selecting `02_RESULTS` opens the same run in the exporter. The ZIP is checked against its manifest before publication under the run's `07_EXPORT_ZIP`. Historical standalone folders keep their local ZIP destination. [History review ZIP guide](../source/components/ui/history_review_tools.py.md)

The overview PNG and the additional X-only roof history PNG publish directly to `04_FIGURES` in managed runs. Standalone runs keep their figures beside the histories. If rendering fails, the summary and log report the warning and the accepted CSV histories remain available. [Output publication guide](../source/components/linear_time_history/runner_and_gui.py.md#saved-figure-publication)

For a new canonical run, **Open saved Excel** checks the workbook against the selected summary and opens `03_EXCEL/NBC105_Linear_Time_History_V115.xlsx` in that run. The existing lookup also finds the workbook beside the summary for older and standalone exports. If workbook publication fails, the summary records the warning and the accepted CSV histories stay available. [Workbook publication guide](../source/components/linear_time_history/runner_and_gui.py.md#saved-workbook-publication)

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


The V133 archive audit checks the saved XY and YX full-model linear synthetic setup and reconciles its comparison with the V132 summary. Open the managed copy’s `02_RESULTS` directory to choose the synthetic linear scope. [V133 archive audit](../source/tools/audit_synthetic_worked_example_archive.py.md)

The V134 archive audit preserves a preliminary Loma Prieta summary with its input audit. Select the copied `02_RESULTS/Preliminary_Linear_Summary` directory to review the saved summary. The referenced XY and YX history CSVs are absent. [V134 archive audit](../source/tools/audit_v134_worked_example_archive.py.md)

## 2026-12-05 — Module 24 history-channel input integrity

The shared LTHA/NLTHA input reader rejects duplicate normalized storey names or storey numbers, nonfinite elevations and model-base elevation, and nonfinite computed storey heights. Unique master-node and increasing-height rules remain in force. Valid story ordering, height calculation, waveform bytes, time steps, scales, native recorder query order and solver settings are unchanged. Names are used as history dictionary keys; duplicate labels would otherwise overwrite another floor's channels. Regression uses synthetic AT2 and story CSV files. No physical geometry equivalence or native analysis approval is inferred.

## 2026-12-05 — consistent LTHA diagnostic report scope

The existing per-case accepted-history gate and numerical responses remain authoritative. When any case in a batch is truncated, the aggregate record-set/statistic labels, pair summaries, X-only envelope, JSON assessment scope, overview and X-only plots, Excel aggregation and method sheet, and final report log identify the whole batch as diagnostic. A preliminary full-duration subset retains its existing preliminary status. X-only overview labels no longer imply XY/YX or a hard-coded six-record count. No change to aggregation values, drift numerical screens, source inputs, integration, solver, tolerances or engineering acceptance gates. The numeric drift screen is not a code acceptance finding. Local isolated Python replay of the previous display expression and proposed scope logic: 2/4 before, 4/4 after; production callback/label tests added, CI pending at creation. Native ETABS/OpenSees runs not executed.
