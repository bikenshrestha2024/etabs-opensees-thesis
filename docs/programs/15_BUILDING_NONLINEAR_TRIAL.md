# 15 — Short nonlinear diagnostic trial

**Current launcher:** [`27_BUILDING_NONLINEAR_TRIAL.py`](../../27_BUILDING_NONLINEAR_TRIAL.py)  
**Historical command:** `python tools/run_workflow.py 08_BUILDING_NONLINEAR_TRIAL.py` (compatibility dispatcher).

## Goal
Open the exploratory nonlinear history GUI after explicitly selecting an assembled export. Cancelling the folder dialog closes the hidden root; closing the exploratory window closes the standalone launcher. Stage 17 and its legacy alias reuse this startup path. Set a positive trial duration before starting a short run. The GUI starts with a duration of zero, which requests the full record. The [triage program](21_NLTHA_TRIAGE.md) can prepare controlled ZERO/X/Y/XY short probes.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `27_BUILDING_NONLINEAR_TRIAL.py` and run. Alternatively from the repository root invoke `python 27_BUILDING_NONLINEAR_TRIAL.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## Review a finished trial

Open the orientation's `Case_Summary.json` for its accepted-history gate and `Response_Recorder_Index.json` for the published recorder list. `Concurrent_Final_Frame_Actions.csv` contains the six local force and moment components at each end of every frame that supplies the twelve-component native response at the terminal accepted clock. An unavailable frame tag is listed in `final_frame_actions` in the case summary. The snapshot is included in `response_artifacts_sha256` when published. The case summary follows the snapshot and index during publication. [Archived V140 short trial](../../Regression_Trial_V140/README.md)

The V133 diagnostic archive has separate one-storey fixture histories for committed-stiffness and modal damping. For a managed copy, select `02_RESULTS` in the history viewer and choose one configuration. Each motion runs for 0.5 s with synthetic input. [V133 archive audit](../source/tools/audit_synthetic_worked_example_archive.py.md)

## Recover a saved trial

Select the assembled export, click **Recover report from saved trial**, and choose the original run folder. The run must contain `RunConfig.json`, `ASSUMPTIONS_NOT_DESIGN.json`, `isolated_model/OpenSees_Complete_Model_Data_V118.json`, and at least one configured orientation CSV. Recovery reads the original run and writes a new case beneath the selected export at `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/SAVED_TRIAL_RECOVERY/<run-id>/`.

| Path within the new run | Contents |
| --- | --- |
| `00_INPUT_SOURCE/CASE_MANIFEST.json` | Recovery publication status and solver scope |
| `02_RESULTS/Recovered_Summary.json` | Saved input hashes, recovered orientation summaries and missing orientations |
| `02_RESULTS/<orientation>/` | Original CSV bytes and the calculated per-orientation summary |
| `04_FIGURES/<orientation>/` | Recovered roof history and building response plots |

The summary records how far the accepted history reaches. Confirm original solver termination, convergence and full-record eligibility from the original run evidence. The [V140 archive](../../Recovered_1s_Trial_V140/README.md) is an example of postprocessing a saved one-second trial. Selecting a history in the response viewer displays it without exporting files. Use **Save plot…** to write a PNG or PDF to a new filename.

The V138 archive audit verifies both saved 0.05 s startup trials and the separate wall diagnostic logs. Its managed copies keep the original recovery inputs together. For recovery select `02_RESULTS/XY_StartUp` or `02_RESULTS/YX_StartUp`. [V138 archive audit](../source/tools/audit_v138_worked_example_archive.py.md)

The V144 exploratory run recorded a gravity checkpoint and interrupted modal analysis. Use its read-only audit to inspect the saved totals and the separate SLS checkpoint embedded in its inventory. Recovery of a response history requires the original history files. [V144 gravity audit](../source/tools/audit_exploratory_gravity_archive.py.md)
