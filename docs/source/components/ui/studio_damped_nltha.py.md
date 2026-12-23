# Damped NLTHA run form

[Source](../../../../components/ui/studio_damped_nltha.py) · [Runner](../nonlinear_time_history/damped_outrigger.py.md) · [Operating guide](../../../programs/OPENSEES_STUDIO.md)

Tab 4 of the FVD window. The stage name is `DAMPED_NLTHA`. It opens from the main GUI, the Studio menu, Module 37, the guided sequence, the dock in both Studio editions, the nonlinear history window and its blocker dialog. All of them open this one form.

`make_jobs` creates one process per case, pair and direction. `job_command` builds the same command a terminal user would type, bound to the model hash. `Queue` starts one job at a time and adds parallel workers only when the measured free memory covers 1.5 GB per elastic-tower run or 6 GB per nonlinear RC run (4.9 GB was measured), plus the desktop reserve in [batch execution](../nonlinear_time_history/batch_execution.py.md). Waiting jobs need the window to stay open. Active jobs continue after it closes. **Stop** ends only the processes started by that window and marks their folders `STOPPED BY USER`. Accepted steps stay on disk.

**Set all M0–M6 nonlinear** fills the form for full records in both directions with nonlinear beams, columns, walls, coupling beams, steel braces and FVDs. Each layout keeps its own damper size. Press **Start** to run them. `still_needed` leaves out a full record that is finished or still running with the same choices. The line under the table lists every layout and direction, including those with no run.

**Steel** chooses between the [designed bars](../nonlinear_time_history/designed_reinforcement.py.md) of every member and one template per section size. **Steel design** opens the newest saved design.

**Column core**, **Beam core**, **Coupling beams**, **Wall ends** and **Steel braces** apply to nonlinear RC runs. The table adds the highest pier stress ratio and coupling-beam rotation from the [wall checks](../nonlinear_time_history/wall_coupling_checks.py.md).

The table reads the saved run folders of the exact model hash every five seconds. **Trial (partial)** means the record was not completed. An active run with no update for 15 minutes shows **NO RECENT UPDATE**. The drift columns are peak edge drifts beside the NBC 105:2025 limit. They are a screen and not design acceptance. Nonlinear RC runs keep their detailed results in the run folder.

**Result figures** opens the [result book](../nonlinear_time_history/result_book.py.md) of the selected run and creates it when needed. For **Compare layouts**, tick **All linked M0–M6** and select one finished run of each layout with Ctrl. The runs need the same earthquake, direction, limit state, model options and length.
