# Damped NLTHA run form

For an external trial select its row, then choose **Live trials & sizes**. The [trial monitor](trial_runs.py.md) uses the entire folder path to distinguish matching earthquake names in separate studies. **Check selected run** reads that trial's own published checks. The base case section cards retain the base case assignments.

A case group with `Nonlinear_Queue/PAUSE_STARTS` blocks new Studio launches and takeovers. The queue still polls existing child processes. It sends no per-run pause command for this flag. Resume all cannot clear it. Older dispatchers already in memory require separate handling. Do not resume an old dispatcher to test changed sections. Its waiting jobs retain their original model hashes.

Depth650 tabs 13 and 14 show [reinforcement cages and 3D assignments](assignment_tabs.py.md). They are read-only. Switching a drawing to a trial or preview leaves both the form and queue inputs unchanged.

[Source](../../../../components/ui/studio_damped_nltha.py) · [Runner](../nonlinear_time_history/damped_outrigger.py.md) · [Operating guide](../../../programs/OPENSEES_STUDIO.md)

The shared table shows [live response peaks](live_nltha.py.md) for running nonlinear RC jobs. The active worker count can be below the configured ceiling while a setup or resource check is pending.

Tab 4 of the FVD window. The stage name is `DAMPED_NLTHA`. It opens from the main GUI, the Studio menu, Module 37, the guided sequence, the dock in both Studio editions, the nonlinear history window and its blocker dialog. All of them open this one form.

`make_jobs` creates one process per case, pair and direction. `job_command` builds the same command a terminal user would type, bound to the model hash. `Queue` starts one job at a time and adds parallel workers only when the measured free memory covers 1.5 GB per elastic-tower run or 2.5 GB per nonlinear RC run with designed steel (2.1 GB peak was measured, 6.1 GB with template sections), plus the desktop reserve in [batch execution](../nonlinear_time_history/batch_execution.py.md). The first nonlinear run of a layout solves the elastic coupling-beam shear, and that modal solution held 7.0 GB for a moment. The run counts with 7.5 GB until its log shows the first gravity step, and the next run waits for that. The result is saved in `Coupling_Beam_Demand`. Later runs of the same model and limit state read it. Three of them were measured with a peak of 2.3 GB in the set-up, so they count with 2.5 GB from the start and more of them run together. With **Keep running when this window closes** the runs go to a separate queue process, so waiting jobs start without the window. Its table is `Nonlinear_Queue/<time>/Status.json` beside the layouts. Without the tick, waiting jobs need the window. **Stop** ends the runs of that queue or window and marks their folders `STOPPED BY USER`. Accepted steps stay on disk.

**Quick check M0–M6** fills the form for the [standard short runs](../nonlinear_time_history/peak_window.py.md): the same nonlinear model, all linked pairs, XY and YX, only the seconds with the largest member demands. The queue starts with the interval that shows most, for all layouts, so it can be stopped early.

**Full records M0–M6** fills the form for full records in both directions with nonlinear beams, columns, walls, coupling beams, steel braces and FVDs. Each layout keeps its own damper size. Press **Start** to run them. `still_needed` leaves out a full record that is finished or still running with the same choices. The line under the table lists every layout and direction, including those with no run. Set **Direction** to `XY` for the shorter project check with one direction. NBC 105:2025 §9.3.2.3(c) asks for XY and YX, and the line says so while one is open.

**Beam axial × EA** is the axial stiffness share of the [beam release](../model/beam_axial_release.py.md). The start value 1e-05 lets cracked beams grow longer under the rigid floors, and 1 holds them as in earlier runs.

**Hinge pinching** `TESTED` gives the coupling beams the [pinched loops of a tested short beam](../sections/coupling_beam_hinge.py.md#pinching). `NONE` repeats runs before 25 December 2026. A run without pinching never counts as a finished run with it.

**Hinge start × beam**, **Tolerance m** and **Time step s** are the settings checked in the [speed and accuracy study](../../../validation/20261223_NLTHA_SPEED/README.md). The nonlinear model starts with 0.005 s. An empty time step means the default of the chosen model. **Parallel runs** goes up to seven, one for each layout. A run needs about 2.5 GB of memory.

Select a result row for measured solver and recorder time. Coverage is
grouped by motion, limit state and beam axial setting. Start checks the
exact plan, model, configuration, motion order, sizing receipt and, for
designed bars, the design digest. Expired or unbound records remain visible.
Repeated full jobs are removed within a submission. Short trials can be repeated.
The form schedules the same direction across layouts first to reduce concurrent
preparation of a single case. See the [M6 comparison](../../../validation/20261224_DAMPED_COST.md).

The same queue runs without a window:

```powershell
python -m components.ui.studio_damped_nltha "D:\Thesis\Layouts" --workers 2
```

It runs M0 to M6 with every member nonlinear, XY of all layouts first and then YX. `--dry-run` lists the runs, `--only M0 M6` limits them, and an empty file named `STOP` in the queue folder ends it.

**Steel** chooses between the [designed bars](../nonlinear_time_history/designed_reinforcement.py.md) of every member and one template per section size. **Steel design** opens the newest saved design.

**Column core**, **Beam core**, **Coupling beams**, **Wall ends** and **Steel braces** apply to nonlinear RC runs. The **Wall/pier** column gives the highest wall shear over the limit of [ACI 318-25](../nonlinear_time_history/aci_wall_shear.py.md), first for all walls of a direction and then for single piers. The mean of the records decides. Older runs show the ratio to the NBC design limit with the mark NBC. The table adds the highest coupling-beam rotation from the [wall checks](../nonlinear_time_history/wall_coupling_checks.py.md).

The table reads the saved run folders of the exact model hash every five seconds. **Interval done** is a finished quick check interval and no full record. **Trial (partial)** means the record was not completed. A stopped run still shows how far it came and its peaks up to there. An active run with no update for 15 minutes shows **NO RECENT UPDATE**. **Pace** shows the iterations and seconds per step of the last 100 steps of a running nonlinear model, and **Left h** the hours that remain at that pace. Later parts of a record can be slower. Both come from the [step log](../nonlinear_time_history/step_performance.py.md). All columns fit the window, and a scrollbar below the table reaches them in a narrower one. **Ended early** means the process is gone without a final result, for example after a stop or restart. Its time is the last accepted step. The drift columns are peak edge drifts beside the NBC 105:2025 limit. They are a screen and not design acceptance. Nonlinear RC runs keep their detailed results in the run folder.

**Result figures** opens the [result book](../nonlinear_time_history/result_book.py.md) of the selected run and creates it when needed. A run that still goes or was stopped can be drawn too, as far as it was saved. **Excel and Word** writes the [run report](../nonlinear_time_history/run_report.py.md) with its dashboard and opens the folder. **Member history** asks for a kind and a name, such as `beam 742`, and saves every step of that member as a CSV file. **Check all records** runs the [check of every member over all records](../nonlinear_time_history/record_demands.py.md) for the folder with M0 to M6. **Peak times** opens the [published times and intervals](../../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx) of all member types. **Size dampers** sizes the dampers of M2, M4 and M6 on the [present buildings](../sections/fvd_building_sizing.py.md) over the full earthquakes and opens the Excel and Word report. For **Compare layouts**, tick **All linked M0–M6** and select one finished run of each layout with Ctrl. The runs need the same earthquake, direction, limit state, model options and length.

The FVD columns show the largest force and stroke of every run, also of one that was stopped. A layout without dampers shows **no FVD**.

## Short trials around the largest demands

Press **Quick check M0–M6**, choose `largest demands` under Seconds, or give the windowless queue `--peak-window`. Each selected pair then runs only [the seconds in which its members are loaded most](../nonlinear_time_history/peak_window.py.md), with one run for each interval. XY and YX have intervals of their own. A finished trial of the same model, design, settings and seconds is left out of the next queue. It never counts as a full record.

## Buttons added on 25 December 2026

- **Elastic member check** runs every member of the open layout under the linked records on the elastic building ([guide](../linear_time_history/member_check.py.md)).
- **Same bars M0–M6** designs one set of bars that carries all layouts of the folder ([guide](../nbc105/common_design.py.md)). Use it before the nonlinear runs, because they read the newest bar design of each layout.

## Sections of the form

| Section | Content |
| --- | --- |
| 1 Earthquake | Pairs with their studied seconds in XY and YX and the length of the whole record, direction, limit state, seconds, damping, all layouts |
| 2 Concrete model | Model, steel, cores, wall ends, coupling beams and their hinges, axial share of the beams |
| 3 Braces and dampers | Brace model, host braces, damper coefficient and its factor |
| 4 Solver and workers | Solver, tolerance, time step, parallel runs |
| Sizes | Beams, columns, shear walls, steel plate, coupling beams, steel braces and dampers in one line, always in view |
| 5 Progress and peaks | Filters, table of all runs, measured time, state of the queue |
| 6 Choose | Quick check, full records, pairs, peak times |
| 7 Run | **Start all**, **Pause all**, **Resume all**, **Stop all** |
| 8 Selected run | **Start selected**, pause and resume of one run, its folder, figures, report and member history |
| 9 Queue order | **Move to front**, **Move up**, **Move down**, **Move last**, **Remove** |
| 10 All layouts | Bars, steel, elastic check, damper sizes, comparison, all records |
| 11 Sizes and strengths | Unconfined and confined values of the chosen member type and size. See [sizes and strengths](size_strengths.py.md) |

The sections move to the next row on a narrow window. Sections 5 and 11 are two tabs in the same place.

**Filters.** The table can show one earthquake, one direction, one layout and one state. **Remaining** means running and waiting runs together. **Finished**, **Running**, **Waiting** and **Stopped** show one state. The text beside **Show all** counts the rows in view. Use **↓ finished** to scroll to the first highlighted result. This keeps the current selection.

Finished records appear at the bottom in pale teal. Earthquakes follow their first occurrence in the study order. Each earthquake shows XY before YX. Separate intervals are ordered by their starting time and each interval lists M0 through M6. A highlight only indicates that the requested interval or record finished. It does not imply a design pass. Waiting jobs retain their dispatch order. A filter only hides rows. The queue and the chosen runs stay as they are.

**Move columns.** The table keeps its columns wide enough for every number. On a narrow window it scrolls sideways with the bar below it or with the two arrow buttons. The arrows are grey when all columns are in view.

**Remark** names a finished run that has to be repeated at the very end because it saved only a part of the steel plate forces. See [run health](../nonlinear_time_history/run_health.py.md).

**Top X mm and Top Y mm** are the largest movements of the top storey in X and Y. Every run records them at each accepted step in `BaseShear_RoofDisplacement_XY.csv` or `_YX.csv`, together with the base shear. All other storeys are in `Building_Nonlinear_history.csv`. The figure **Roof displacement history** of the result book draws both over time.

**Pause all** holds the queue and every open run without closing OpenSees. **Resume all** continues at the same step. **Stop all** closes the runs, names each one with its time, and starts with No chosen. See [queue control](queue_control.py.md). A closed run cannot be resumed. The form then says whether the same run already works again.

**Parallel runs** also changes the limit of a queue that works now. **Start all** starts every run chosen in the form that is not finished, running or waiting, so pressing it twice repeats nothing. While a queue works, new runs go behind its waiting runs and no second queue opens. When everything is on hold it resumes.

**Start selected** works on the rows chosen in the table:

| Row | What happens |
| --- | --- |
| Stopped or failed | The same run with the same choices starts again from 0 s and takes the next free place |
| Waiting | It moves to the front of its queue |
| Paused | It continues at its step |
| Running, or running again in another row | The form says where it is and starts nothing |
| Finished | The form says that its results are saved |

It never closes another run. A second queue beside a working one starts its first run only when enough memory is free.

**Order and memory.** A run starts as soon as another one ends and the free memory is enough. The first run of a layout calculates its coupling-beam strength once and needs about 7.5 GiB more for that. One smaller run may pass it. After that the memory of the finished runs is kept for it, so a complete set of M0 to M6 stays together. A run past gravity counts with all the memory it has allocated, about 2.7 GiB, also when Windows has moved a part of it out of physical memory. It does not grow further, so the next run needs 2.5 GiB and the 2 GiB kept for the desktop.

**Marker of the earthquake.** Section 1 lists the studied seconds of every earthquake in XY and YX and the length of the whole record. The bar below the table draws them for the chosen run: grey is the whole earthquake, light blue the studied seconds and dark blue the part that is calculated. How the seconds were chosen is in [peak time intervals](../nonlinear_time_history/peak_window.py.md).

**Queue order** works on the waiting rows chosen in the table. Several rows move together and keep their order. **Remove** takes a run out of the queue after a question. A waiting run leaves without any loss. A run that works now is closed, and the question names the time it has reached. **Start selected** or **Start all** puts a removed run back. Results on disk are never deleted.

**Closed attempts.** A run that was stopped and started again would stand twice in the table, once as STOPPED BY USER and once as RUNNING. Nothing is calculated twice. The table hides a closed attempt when the same run is finished, works, waits or has a later attempt. The box above the table shows how many are hidden and brings them back.

**A queue of an older version** keeps the order and the number of runs it was started with. When a button needs more, the form offers to hand the queue over. The new program first checks that the table matches the job list and that every open solver is found by its process number. Then the old queue program ends, and the new one goes on with the same solvers. They are processes of their own, so no run is closed or repeated. The same from a terminal: `python -m components.ui.studio_damped_nltha --take-over "<queue folder>"`.

## Controlled comparison

Select a single running row and use **Pause selected**. Wait for **PAUSED LIVE** before Windows hibernation. Keep the worker open. On wake choose **Resume selected**. A stopped or crashed OpenSees process needs a new attempt. A short window never satisfies full duration.

## Current M45 comparison

[Connection and pilot review](../../../../docs/validation/20261227_JOINTS_AND_PILOT/README.md) checks the seven saved models, configurations and bar schedules before displaying the shared trial page. A newer reinforcement design invalidates the link. The P36 study defaults to Northridge in the damped form. Explicit event selection and archived runs remain available. Trial bars are never installed by the review.

The M0–M6 quick queue uses the exact 19 published intervals in rank order. Both components are verified in A/B order against Intervals.json before assigning XY or YX. The CLI for the Studio queue defaults to all eight events in quick mode. A changed record, missing part or a different time window requires a new review. A startup diagnostic cannot complete a quick interval.

## Depth650 live queue

The base form may be on M0. With **All linked M0–M6** selected, the coefficient shown comes from the current linked device receipts. A common nominal value appears once, with the applicable layouts and exponent below it. The control reads **No FVD** on undamped layouts. Displaying the stored coefficient leaves the global override unset. A missing or stale receipt is an input error.

The saved run folder identifies its Python process. The pause or resume request also checks the control PID against that folder. Before a worker writes its run files the monitor can show a waiting or starting row directly from the active queue. Such a row has no result folder yet. The table refreshes every five seconds. A bad result row gives a diagnostic alongside other rows. With less than 12 GiB free, the dispatcher waits before starting new work. Existing workers continue writing their recorders.

Open the [study notes](../../../validation/20261227_DEPTH650_4000/README.md) for the monitored batch and snapshots. A queue status of DONE refers only to the process exit.

## Depth650 batch

The Depth650 monitor initializes its worker count from the current queue. A prepared queue can take over existing workers after verifying the original supervisor has exited. The monitor can be closed independently. Timing and status come from Studio job records. The requested batch, audit and storage controls are documented in docs/validation/20261227_DEPTH650_4000/README.md.

## Active time and controls

The main Studio and both editions show the [queue estimate](queue_pace.py.md) and [per-run active hours](../nonlinear_time_history/active_timing.py.md) together. Use **Pause all** and **Resume all** for the queue, or **Pause selected** and **Resume selected** for one live row. **Hibernate PC** asks for confirmation before suspending Windows. On wake, check that the times advance. Resume any manual holds. Hibernation relies on Windows restoring the live session. Restarting the PC can lose a running solver’s state.

The Depth650 desktop launcher reuses the open window when invoked again. The legacy `observe` shortcut now opens the same controls. Reattaching leaves the detached queue and worker count unchanged.

## Runs of trial buildings

**Live trials** and **Hibernate PC** are available in the Depth650 and Trial 1 and 2 forms of both editions. A terminal warning stays visible even when filters hide the row. **Keep new queue running on close** applies only to a queue launched from the form. It cannot detach an existing solver from its terminal.

The table also lists runs outside the M0 to M6 folders, such as **M5 Trial 1** and **M5 present**. [trial_runs](trial_runs.py.md) finds them. The layout filter keeps them with their layout. They show progress and live peaks like the other runs, and **Pause selected**, folder, figures, report and member history work. The buttons for all runs leave them alone.
