# Runs of trial buildings

[Module](../../../../components/ui/trial_runs.py) · [Run form](studio_damped_nltha.py.md) · [Outrigger beam trials](../../../validation/20261230_OUTRIGGER_BEAMS/README.md)

A trial building has its own folder, so its runs lie outside the case folders of M0 to M6. The run form lists only runs below those folders. This module finds the trials at fixed places below the outputs folder:

| Place | Name in the table |
| --- | --- |
| `OutriggerBeams/T1/Nonlinear/Runs` | M5 Trial 1 |
| `OutriggerBeams/T1/Nonlinear_M0_M6/Runs` | M0 to M6 Trial 1 common, one set of bars |
| `OutriggerBeams/T2/Nonlinear/Runs` | M5 Trial 2 |
| `OutriggerBeams/T2/Nonlinear_M0_M6/Runs` | Trial 2 common, when available |
| `OutriggerBeams/B21/Nonlinear/Runs` | M5 B21, isolated Gorkha XY trial |
| `Study42/Trials/Runs` | M5 present, the building with 55 mm plates in storeys 1 to 5 |

A folder counts as a trial when `Identity.json` lies beside the run folder. The newest run comes first.

The names of the other run folders end in the number of their process. A trial folder has no such number. Its worker holds a lock in `Control`, and [pilot_control](../nonlinear_time_history/pilot_control.py.md) reads from it whether the worker still lives. A run without that file is still in its setup.

## Live trials

[Dampers M2 / M4 / M6](damper_review.py.md) compares indexed per-device demands, peak events and member evidence. Its queue line uses only the common Trial 1 runs. Choose **Member checks** on that tab to see the published P36 nonlinear member results.

The monitor opens on [All running trials](trial_comparison.py.md). Each active run gets a column automatically. [M5 Gorkha XY · All members](trial_gorkha.py.md) keeps all four comparison columns visible as trials finish. **Progress and individual sizes** keeps the progress table, [Trial sizes](trial_sizes.py.md), member checks and **Pin for comparison**. The main Studio form keeps its selected run on that tab. A prepared case can be viewed without starting it.

Open **Live NLTHA trials.cmd**, **Live trials & sizes** on the NLTHA form or **Live trials** in the standalone plate window. The window reads clocks every five seconds. Close and reopen it without starting a run. The queue buttons belong to the current building. Use **Pause selected** or **Resume selected** in the main form for a live trial. Start and reorder actions reject selections that include external trials.

Above the table one line shows the queue of the 133 short runs of M0 to M6 (`queue_state`): finished, on GitHub, running, waiting and the next run. Its button changes with the state:

| Button | What it does |
| --- | --- |
| Hold new runs | Nothing new starts. Running runs go on (`hold_queue`) |
| Continue queue | The queue starts runs again |
| Start queue | Starts the queue program after a restart of the PC. Finished runs are not repeated |

| Worker | What to do |
| --- | --- |
| Original terminal | Minimize the original black terminal. Closing it can end its solver. The monitor can be closed independently. The warning clears when the terminal run ends. |
| Terminal hidden | Studio can close safely. The original terminal is hidden and the solver still depends on it. Restoring the original terminal brings back the warning. |
| Unverified | Studio could not verify the launch yet. Leave any original terminal open. |
| Background | The verified trial uses the windowless interpreter or the independent batch launcher. Before its first step a run is known from the list of the working queue. Closing the monitor leaves it running. |
| L5 batch | A separate controller owns this worker. The monitor can close. |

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

Select **Member review** or run the module with the outputs directory and --gui --review. Six T1 and Gorkha receipts appear together. **Progress and individual sizes** also offers earlier Kocaeli reviews. Closing the monitor destroys only its readers. Nothing here starts a solver or changes a hold.
