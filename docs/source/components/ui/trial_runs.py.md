# Runs of trial buildings

[Module](../../../../components/ui/trial_runs.py) · [Run form](studio_damped_nltha.py.md) · [Outrigger beam trials](../../../validation/20261230_OUTRIGGER_BEAMS/README.md)

A trial building has its own folder, so its runs lie outside the case folders of M0 to M6. The run form lists only runs below those folders. This module finds the trials at fixed places below the outputs folder:

| Place | Name in the table |
| --- | --- |
| `OutriggerBeams/T1/Nonlinear/Runs` | M5 Trial 1 |
| `OutriggerBeams/T1/Nonlinear_M0_M6/Runs` | M0 to M6 Trial 1 common, one set of bars |
| `OutriggerBeams/T1/Critical/Runs` | M2, M4 or M6 T1 critical, separate Kocaeli YX tests |
| `OutriggerBeams/T2/Nonlinear/Runs` | M5 Trial 2 |
| `OutriggerBeams/T2/Nonlinear_M0_M6/Runs` | Trial 2 common, when available |
| `OutriggerBeams/T3/Critical/Runs` | M0 to M6 T3 critical, independent of Trial 1 |
| `OutriggerBeams/T3/Nonlinear_M0_M6/Runs` | M0 to M6 Final sizes, the queue in use since 31 December 2026 |
| `OutriggerBeams/B21/Nonlinear/Runs` | M5 B21, isolated Gorkha XY trial |
| `Study42/Trials/Runs` | M5 present, the building with 55 mm plates in storeys 1 to 5 |

A folder counts as a trial when `Identity.json` lies beside the run folder. The newest run comes first.

The names of the other run folders end in the number of their process. A trial folder has no such number. Its worker holds a lock in `Control`, and [pilot_control](../nonlinear_time_history/pilot_control.py.md) reads from it whether the worker still lives. A run without that file is still in its setup.

## Live trials

The monitor title carries the latest sizing review number. [Dampers M2 / M4 / M6](damper_results.py.md) shows force and stroke of the dampers in every finished run with their hysteresis curves. [Dampers of Trial 1](damper_review.py.md), among the earlier trials, compares indexed per-device demands, peak events and member evidence. Its activity line distinguishes common queue runs from separate critical tests. Choose **Member checks** on that tab to see the published T1 Loma Prieta XY evidence.

Both Trial 3 Studio editions provide **Live trials & sizes**. The **T3 critical** line shows the isolated queue snapshot, including finished, waiting and active counts, holds and next motion. A missing controller lock or a mismatched process leaves only saved counts. The controls on the **Trial 1 common** line belong exclusively to Trial 1. The T3 line has no start or resume button.

For T3, **Background** requires the matching job identity and queue entry, the queue owner and its Python child, the exact worker command including layout, event, axis, part and log, and consistent process creation times. A trusted child can appear during setup before the first control update. Closing the monitor only closes the reader. Hibernation pauses the PC.

When a T3 run finishes, the **Member checks** column shows the status of its [local report](trial_t3_reports.py.md), including gaps and rounded values. Double-click the row to inspect the summary or open its Excel and Word files.

[46 MAIN NLTHA RUN](../../../programs/MAIN_NLTHA_RUN.md) starts this form. Its tabs are: run queue, members, results, NLTHA curves and values, member review, interaction and joints, dampers, all running trials, progress and individual sizes, and earlier trials. The first seven show only the building of today. **Earlier trials** holds the closed ones and reads them only when it is open.

**Member checks** and **Open run folder** act on the run that is marked on the open tab. A double-click on a line does the same as **Member checks**. A run without a result leads to the finished runs of its earthquake, and a line there gives its state.

The monitor opens on the [run queue](run_queue.py.md) with all earthquakes, the order and the pauses. [Members](member_details_tab.py.md) shows strengths, cover, bars, drawings and hysteresis of each member. [All running trials](trial_comparison.py.md) compares the active ones. Each active run gets a column automatically. [M5 Gorkha XY · All members](trial_gorkha.py.md) keeps all four comparison columns visible as trials finish. **Progress and individual sizes** keeps the progress table, [Trial sizes](trial_sizes.py.md), member checks and **Pin for comparison**. The main Studio form keeps its selected run on that tab. A prepared case can be viewed without starting it.

Open **46 MAIN NLTHA RUN.cmd**, **Live trials & sizes** on the NLTHA form or **Live trials** in the standalone plate window. The window reads clocks every five seconds. Close and reopen it without starting a run. The queue buttons belong to the current building. Use **Pause selected** or **Resume selected** in the main form for a live trial. Start and reorder actions reject selections that include external trials.

Above the tabs one line shows the queue of the 126 short runs of M0 to M6 with the final sizes (`queue_state`). The earlier Trial 1 queue is on hold and its finished runs stay in the lists. An unfinished run in the folder `Critical` beside the queue locks Start and Continue, a finished one does not. The line gives: finished, on GitHub, running, waiting and the next run. Its button changes with the state:

| Button | What it does |
| --- | --- |
| Hold new runs | Nothing new starts. Running runs go on (`hold_queue`). The queue also holds itself after two runs in a row without a result, and then the line says so |
| Continue queue | The queue starts runs again |
| Start queue | Starts the queue program after a restart of the PC. Finished runs are not repeated |

The critical checks reuse the corresponding common trial identifiers. While critical admission is in progress or separate job folders remain under `Critical/Runs`, Studio blocks Start and Continue to avoid submitting those cases twice. The hold action remains available for a running queue. Studio rechecks the queue action on click. Reconcile the critical runs with the common queue before releasing the hold.

| Worker | What to do |
| --- | --- |
| Original terminal | Minimize the original black terminal. Closing it can end its solver. The monitor can be closed independently. The warning clears when the terminal run ends. |
| Terminal hidden | Studio can close safely. The original terminal is hidden and the solver still depends on it. Restoring the original terminal brings back the warning. |
| Unverified | Studio could not verify the launch yet. Leave any original terminal open. |
| Background | The verified trial uses the windowless interpreter or the independent batch launcher. Before its first step a run is known from the list of the working queue. Closing the monitor leaves it running. |
| L5 batch | A separate controller owns this worker. The monitor can close. |

For T1 critical, **Background** requires a Kocaeli YX job for M2, M4 or M6 and the matching process ID, creation time and layout in `Critical/<layout>/Launch.json`. Studio verifies the live Python command, including the absolute Review 51 script path, outputs folder and worker argument. When the control record appears it must agree with the launch receipt. Studio reads the launch information without changing any worker.

The [single-run launcher](../../../validation/20261230_OUTRIGGER_BEAMS/nonlinear_run.py) uses pythonw and a log. The [batch](../../../validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py) creates workers without a console. Retain the signed scripts and prepared identities. The original terminal session uses a different bar set from Trial 1 common. Never relaunch an active case to attach the monitor.

[Hibernate PC](studio_hibernate.py.md) asks for confirmation and suspends the entire computer. Keep any solver terminal open through the sleep and wake cycle. Verify progress on return. A power cycle or failed resume can lose the solver state.

The monitor only reads local visibility information. For an existing trial with a hidden console, a private `StudioTerminal/<worker pid>.json` file under the outputs directory binds the run identifier and worker creation time to the window handle, title and Windows Terminal process identity. Studio checks visibility at each refresh. A stale or missing binding cannot suppress the console warning. This reader never moves or terminates a solver.

Double-click a completed row or choose **Member checks** to open its [verified review](trial_review.py.md). Active jobs have no final result. The reference count excludes the separate sampled column interaction comparison.

From an Anaconda prompt in the project folder

```
conda activate D:\condaenvs\etabs_env312
python -m components.ui.trial_runs <outputs folder>
python -m components.ui.trial_runs <outputs folder> --gui --gorkha
python -m components.ui.trial_runs <outputs folder> --gui --dampers
```

## Completed interval update

Select **Member review** or run the module with the outputs directory and `--gui --review`. It [lists every finished run](damper_review.py.md#member-review) of the sizes of today with PASS or FAIL. **Member checks** opens all checks of the chosen run there. The closed trials, with the receipts of B21 and T3, are in the window **Earlier trials**. Closing the monitor destroys only its readers.

## Review 52

The monitor marks an interval that ended early as incomplete and hides its time estimate. It keeps common queue reservations separate from the critical runs. A missing queue controller is shown alongside the hold. No run starts when this view opens.

## Review 53

Use `python -m components.ui.trial_runs ../outputs --gui --sizing` to open the member review and its sizing comparison. The monitor opens without starting a solver.

## Review 54

Review 54 and Review 53 have separate Word and Excel links. Both use the same Review 52 baseline.

## Review 55

The Review 55 tab preserves the earlier sizing comparison.

## Review 56

Review 56 keeps its own sizing tab. The M65 and M70 estimates are superseded.

## Review 57

The monitor title follows the latest sizing review. Sizing opens Review 57 first and retains Reviews 53–56 and the separate Trial 3 view. The notice identifies M45, the unconfined ceiling of 50 MPa and the difference between Trial 3 elastic checks and historical nonlinear comparisons. Reading the decisions and opening verified Office reports leave worker controls and assignments unchanged.

## Review 62

The T3 interaction and joints tab uses the fixed Review 62 publication. Live progress stays separate. Closing the monitor does not write solver controls.

## Review 63

Earlier trials provides both the seven-window comparison and the previous five-window cutoff. No additional polling or run controls are used.

## One window with the program of today

A form keeps the program that it was started with. On 1 January 2027 eight forms were open, and the two oldest ones said "No indexed member review" for runs that had a review. Their program of 31 December knew only the first seven runs.

* `close_earlier_forms` presses the close button of the forms of earlier starts. Only [module 46](../../46_MAIN_NLTHA_RUN.py.md) asks for it with `--replace`. Studio, the queue, the runs and the publisher are never touched.
* `program_replaced` compares the time of the loaded files with the start of the form. A form with an earlier program shows a red line, and its button calls `open_again`.

**All running trials** also lists the folder `Proof/Runs` of the final sizes as **Proof run**.
