# Damped NLTHA run form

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

The table reads the saved run folders of the exact model hash every five seconds. **Trial (partial)** means the record was not completed. An active run with no update for 15 minutes shows **NO RECENT UPDATE**. **Pace** shows the iterations and seconds per step of the last 100 steps of a running nonlinear model, and **Left h** the hours that remain at that pace. Later parts of a record can be slower. Both come from the [step log](../nonlinear_time_history/step_performance.py.md). All columns fit the window, and a scrollbar below the table reaches them in a narrower one. **Ended early** means the process is gone without a final result, for example after a stop or restart. Its time is the last accepted step. The drift columns are peak edge drifts beside the NBC 105:2025 limit. They are a screen and not design acceptance. Nonlinear RC runs keep their detailed results in the run folder.

**Result figures** opens the [result book](../nonlinear_time_history/result_book.py.md) of the selected run and creates it when needed. A run that still goes or was stopped can be drawn too, as far as it was saved. **Excel and Word report** writes the [run report](../nonlinear_time_history/run_report.py.md) with its dashboard and opens the folder. **Member history** asks for a kind and a name, such as `beam 742`, and saves every step of that member as a CSV file. **Check all records** runs the [check of every member over all records](../nonlinear_time_history/record_demands.py.md) for the folder with M0 to M6. **Peak times** opens the [published times and intervals](../../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx) of all member types. **Size dampers** sizes the dampers of M2, M4 and M6 on the [present buildings](../sections/fvd_building_sizing.py.md) over the full earthquakes and opens the Excel and Word report. For **Compare layouts**, tick **All linked M0–M6** and select one finished run of each layout with Ctrl. The runs need the same earthquake, direction, limit state, model options and length.

The FVD columns show the largest force and stroke of every run, also of one that was stopped. A layout without dampers shows **no FVD**.

## Short trials around the largest demands

Press **Quick check M0–M6**, choose `largest demands` under Seconds, or give the windowless queue `--peak-window`. Each selected pair then runs only [the seconds in which its members are loaded most](../nonlinear_time_history/peak_window.py.md), with one run for each interval. XY and YX have intervals of their own. A finished trial of the same model, design, settings and seconds is left out of the next queue. It never counts as a full record.

## Buttons added on 25 December 2026

- **Elastic member check** runs every member of the open layout under the linked records on the elastic building ([guide](../linear_time_history/member_check.py.md)).
- **Same bars M0–M6** designs one set of bars that carries all layouts of the folder ([guide](../nbc105/common_design.py.md)). Use it before the nonlinear runs, because they read the newest bar design of each layout.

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
