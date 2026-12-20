# Review M6 response, rejections and recovery

Run from One_Metre after the [queue](m6_direct_queue.py.md) creates `Live.json`. Use the full reviewed checkout for the model map, verified input reader and failure evidence helpers. Set `THESIS_CHECKOUT` to its root. Use one evidence writer per live pair. The display runs separately from the building and writes no files in XY or YX.

```powershell
$env:PYTHONPATH = $env:THESIS_CHECKOUT
D:\condaenvs\etabs_env312\python.exe -B -u -m tools.kobe_recovery.m6_response_watch --watch --link-studios
```

Omit `--watch` for a single snapshot. The writer polls every eight seconds and stops on the queue exit receipt. The optional `--link-studios` verifies the installed and portable project files, saves a private backup and embeds the same evidence page in both. It can replace the recognized temporary 2.45–3.45 s monitor frame once the integrated table is available. Open the [desktop viewer](m6_direct_view.py.md) after the first publication.

## Reading the display

* The upper table compares the latest accepted time with the rejection journal. Each failed attempt counts once even when several attempts have the same start time. The count can advance before the next accepted step. A pending or inconsistent scan withholds attribution and timing. The full-record estimate is hidden during retries and stale or stopped states. [Held references](m6_reference_hold.py.md) have no finish estimate.
* The recovery table counts starts from 2.45 s inclusive to 3.45 s exclusive. The latest rejected target covers the entire history. The next accepted step may cover only a fraction of that interval. The recent 3.45 s projection needs at least 120 seconds of accepted elapsed-time observations, uses at most 30 minutes of samples and can move sharply when cutbacks cluster. The full-record estimate uses the queue's separate weighted rate.
* **Retry history** opens a reloadable snapshot containing the failed target, warning, solution norm, governing free equation, attached members, adjacent header when verified, 40-link rollback signature and next accepted step. The same events are available under `rejections` in `Evidence.json`. See [audit definitions](m6_retry_audit.py.md) and [the M6 study](m6_retry_study.md). Headers remain blank when the scan lacks either spring end or the adjacent leading slab rotation.
* The lower table covers only the two optimized trials. It uses the latest complete 10 ms boundary common to the queue and trial receipts. Checks include all accepted subdivisions through that boundary. During a watch, the reader typically rescans every 0.01 simulated seconds before 0.50 s, then every 0.10 s or when the status, rejection count or window completion changes. A partially written tail leaves the last verified values on screen.
* Wall 405 bottom Fz and vertical strain preserve the signs of their largest absolute readings. FVD force is the largest magnitude over the verified damper set. Force and moment residuals are separate maxima across free equations. Gap divides peak absolute energy error by peak absolute input work. Small early inputs can magnify the percentage.
* Seconds per 10 ms use cumulative dynamic elapsed time from the receipt, including retries and excluding gravity. The receipt may be ahead of the checked response window. A paused or stale history needs a process check before interpreting timing.

Open the [viewer](m6_direct_view.py.md) after the first publication to see all tables. These diagnostics do not establish full-record completion or engineering acceptance.

If a [direct reversal replay](m6_hinge_replay.py.md) is available under `Step_Trials/Direct_W42`, the history page links to its measured response plot and six local control logs. Links appear only with the same complete, recovered XY event. This display check compares the event record and file presence. It does not certify the local experiment or the building.

## Original intervals

The 2.45–3.45 s row uses the latest rejected attempt starting inside that window. It freezes at the upper bound. The status below the row separately counts original intervals recovered and shows their accepted increments. The full Retry history contains all intervals, including starts outside the window. Use its attempt numbers to find the native warning, wall memberships and paired spring ends. See the [analysis of the 25th rejection](m6_retry_study.md#the-25th-rejection-in-each-orientation).

## Iteration cost

The interval line in the desktop GUI and both Studio reports shows how many outer iterations were spent on rejected attempts in the 2.45–3.45 s window. Retry history gives counts since the start as well as the window, the maximum iterations needed for successful steps by size and the number of rejected 10 ms attempts. The rate estimate still uses elapsed wall time. A high rejection fraction does not prove a particular material failed. Estimates disappear during a retry or when receipts are stale.

If the separate [early-cutback queue](m6_direct_queue.py.md) has published its own progress page, the live HTML and retry history link to it. The Direct display rejects candidate receipts in place of an original run. Closing the desktop view leaves the solvers alone.

The monitor reports a native linear solve error separately from a failed convergence test. A linear warning prevents a normal iteration-share report and suppresses that orientation's ETA pending review.


## Sleep, isolated trials and the linked display

The Direct monitor links the [level layout](m6_level_layout.py.md) from the GUI and the Studio evidence frame. It preserves the link to the archived 722 study when every original event field matches and only the new depth or spandrel annotations were added.

A local Window_245_345/Sleep_Intervals.json array can document verified Windows Power-Troubleshooter event 1 intervals. Each entry needs XY and YX keys with source, sleep_utc_s, wake_utc_s, previous and following. Each bounding sample gives wall, elapsed_s and t in seconds. Subtract only a complete interval inside the observed worker gap. The speed and finish display use active time. Raw elapsed times stay in the worker files. On 20 December the confirmed 4,299.60 s sleep was bracketed by accepted clocks around 3.11 s. Correcting this display saved no solver work.

For a separate queue run a separate watcher from One_Metre with the integration checkout on PYTHONPATH.

```powershell
python -B -m tools.kobe_recovery.m6_response_watch --candidate GuardedCutback --watch
```

Select GuardedCutback, CarryHalves or EarlyCutback. Use the corresponding Progress.html link to see this queue's response, timings, retries and checks. The watcher verifies the reservation, controller, policy and worker receipts and stops on that queue's Exit.json. Keep the Direct page and both Studio links attached to the original runs. Candidate mode and `--link-studios` are mutually exclusive.

The Direct evidence and rejection pages link to [Recorders](m6_recorder_view.py.md)
after the independent recorder writer publishes the page. Both Studio views
use the same local evidence link.

## Timing and locations

[The timing study](m6_retry_timing.py.md) explains mean and recent hours left. Estimates apply per worker. The projection is omitted while the journal and progress receipt disagree. The fixed window still covers 2.45–3.45 s. Afterward the live notes follow the latest attempted target. The rejection history presents a separate row from 3.45 s onward. Counts classify each failed attempt once by paired header, jamb, wall-only or other, in that order. The extra-iteration count applies to exhausted 10 ms Newton attempts in Direct. The listed savings are a count of iterations above ten on those attempts and do not account for changes to later steps.

Select GuardedPlan to review a separate planned candidate. Both endpoint clocks and schedule receipts must agree with Start.json, including the native journal hashes. Preselected substeps count as accepted increments if they converge. Only actual rejections enter the failed-step count. The optional local Solver_Review.html snapshot links the [wall](M6_FRAME_WALL_REVIEW.md) and [damper](M6_DAMPER_BRACE_REVIEW.md) reviews.

## Material register

Each Direct publication checks for `Materials.html` beside `Solver_Review.html`. When the file is present, both **Pilot details** and **Retry history** offer the **Material register** with its Excel and Word links. A candidate queue keeps its own results separate. The installed and portable Studio projects show the same live evidence frame.

At startup `--link-studios` adds a direct shortcut on the registered linked results page if the register is available. For a running display or a register published later, use the [desktop link command](m6_direct_view.py.md#material-register-in-both-studio-editions) to refresh the static link and short-path copies without touching the watcher. An older watcher must be replaced separately to load new page-generation code. Keep a single writer for Direct. Do not restart the queue or either solver to update a display.

## Layout screening

When `One_Metre/Layouts_Study/Comparison.html` exists, the Direct evidence and retry pages add **M0–M6 screening**. Each uses a relative link to the same local comparison. Candidate dashboards remain separate. Startup with `--link-studios` adds the shortcut to the shared Studio results page. The [desktop comparison command](m6_direct_view.py.md#m0m6-comparison) can refresh both Studio links independently of a running display. The watcher never runs the study or modifies its results.

**Mesh check** resolves a nonempty, local `One_Metre/Layouts_Study/Mesh.html` alongside the comparison and works even if other reports are still pending. It is available on the Direct evidence and retry pages and both linked Studio views. For a one-time publication from One_Metre with the reviewed checkout on `PYTHONPATH`, run

```powershell
python -B -m tools.kobe_recovery.m6_response_watch --link-studios
python -B -m tools.kobe_recovery.m6_direct_view --material-links --short-links
```

Use a single writer. These commands neither launch solver jobs nor reopen an older desktop. A controller receipt older than 90 seconds, or a queue exit, marks the snapshot historical even when the report was just published. The saved observations remain available. The publisher removes live estimates and preserves completed and failed outcomes. The browser also checks report age when reloading a saved page.

The Direct evidence and retry pages include **Stress checks** when the local report is present. The [viewer link command](m6_direct_view.py.md#stress-checks) updates the shared Studio page without restarting a monitor. The separate candidate dashboards keep their own progress links.
