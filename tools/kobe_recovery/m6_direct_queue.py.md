# Native M6 trial queue

From the prepared One_Metre directory, place [the shared checks](m6_checks.py), [the trial](m6_direct_trial.py), [the comparison](m6_step_compare.py), [the viewer](m6_direct_view.py) and [this queue](m6_direct_queue.py) together in StepDriver. Use the [verified worker environment](m6_direct_trial.py.md), the same session directory and one computational thread per worker. Keep existing active analyses running. Do not run multiple launch controllers for the same slots. The queue refuses concurrent prior dispatchers. It never terminates other processes.

```powershell
$env:KOBE_REVIEW_WORKER = "1"
$env:KOBE_WORKER_REPO = (Resolve-Path "..\..\..\..\m6-clock-reference").Path
$env:PYTHONPATH = (Get-Location).Path
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
D:\condaenvs\etabs_env312\python.exe -B -u StepDriver/m6_direct_queue.py
```

The Windows controller starts XY at the first available slot and YX at the next. Each requires fewer than two occupied slots and at least 10 GiB available RAM for 60 seconds. These are local resource choices, independent of solver convergence. A new process always starts at zero. Start.json is exclusive. Preserve an interrupted directory intact for review before staging another pair. Queue exit, stale data or a solver error cannot count as a completed history.

The private folder M6_Edge_Kobe/Load_Path/Step_Trials/Direct holds Live.json, Progress.html and separate attempt directories. The trial counts include complete rejections between accepted steps. The controller suppresses estimates during a retry. An inconsistent journal is flagged for review. The [evidence monitor](m6_response_watch.py.md) adds native checks and the same count to older running queues. ETAs use measured accepted progress with recent-history weighting. They disappear after 180 seconds without an accepted receipt. The controller attempts matched XY comparison through 0.10, 0.50, 1.24, 2.80, 3.31, 5 and 40.94 s as both records become available. The original YX has different attachments and is shown for workload only. Review the timestamps and Exit.json if a session closes.

The [viewer](m6_direct_view.py.md) reads the same receipts as the linked Studio results. Keep raw private models, receipts and ground motions outside version control.

## Optional concurrent launch

For a fresh attempt alongside older workers, append `--alongside` to the queue command above. Choose one launch mode per attempt. This option permits up to four recognized solver workers in the same directory. It replaces the default two-slot waiting rule with minimums of 1.5 GiB available physical memory, 10.5 GiB free Windows commit capacity and 24 GiB free disk space. Each trial repeats the resource check at launch. A running XY trial must accept its first positive dynamic step before YX can start, staggering gravity assembly. An early XY exit also ends that wait.

The queue polls every 15 seconds. It leaves previous workers running. Suspending those workers requires a separate, intentional [reference hold](m6_reference_hold.py.md). The [response monitor](m6_response_watch.py.md) adds checked peaks and hold status to the queue data. A worker exit releases its queue slot regardless of success. Check the individual terminal receipts before reporting completion.
The finish estimate uses elapsed dynamic time only. After three prior sample times spanning at least five minutes, a 40% recent weight applies even when advances total less than 0.10 s. This prevents a sudden fallback to the much faster early average during repeated cutbacks. Neither the scheduler nor the convergence rules use projected finish times.

## Separate 8/24 comparison

In the prepared One_Metre session use the same pinned worker environment as above. Include the integration checkout on PYTHONPATH so the updated package, including the opening recorder, is available. With the checkout path in `$repo`, the input-only checks are

```powershell
$env:PYTHONPATH = "$repo;$((Get-Location).Path)"
D:\condaenvs\etabs_env312\python.exe -B -m tools.kobe_recovery.m6_direct_trial XY --check --early-cutback
D:\condaenvs\etabs_env312\python.exe -B -m tools.kobe_recovery.m6_direct_trial YX --check --early-cutback
```

Use a fresh session directory for the new receipts under Step_Trials. Keep Direct available in its original location as the reference. The opt-in command is

```powershell
D:\condaenvs\etabs_env312\python.exe -B -u -m tools.kobe_recovery.m6_direct_queue --early-cutback
```

The controller creates EarlyCutback exclusively and waits for normal slots and RAM plus 10.5 GiB of commit headroom and 24 GiB of storage. It refuses `--alongside`. Each orientation starts from zero. No running Direct worker is patched, stopped or resumed. Check EarlyCutback/Progress.html for separate estimates and the files Compare_XY_* and Compare_YX_*. The controller uses matching Direct orientations for the comparisons. It includes a 3.45 s check in addition to the original milestones. Check the note for blocked comparisons and verify that the expected files exist, since reaching a clock value alone does not validate the comparison.

To test recorded subdivisions as well, append `--reuse-through 2.85 2.69` to the opt-in queue command. The two numbers select independently verified XY and YX prefixes. For a single input check append only its own value to the corresponding `--early-cutback --check` command. See [the grid procedure](m6_substep_plan.py.md). This is an alternative experiment in the same exclusive EarlyCutback destination. It cannot overwrite a previous experiment.


## Separate 10/24 trials

Use `--guarded-cutback` in a fresh pair to test ten Newton iterations at 10 ms. Keep 24 iterations on every subdivision. The guarded pair has its own exclusive GuardedCutback folder. It adds comparisons at 2.55, 2.59 and 2.68 s, requires the same checks as EarlyCutback and excludes `--alongside` and keeps recorded grids in a separate folder. Add `--carry-halves` only for an independent CarryHalves experiment. That mode changed the accepted grid in the isolated controls. For optional worker placement see [Windows processor selection](m6_performance_cores.py.md). None of the options changes a loaded trial.

## GuardedPlan pair

Run both [input checks](m6_direct_trial.py.md) first. From the prepared workspace, the corresponding opt-in pair command is

```text
python -B -m tools.kobe_recovery.m6_direct_queue --guarded-cutback --reuse-through 3.31 3.45
```

The two times select the XY and YX Direct prefixes respectively. Each must end at a completed 10 ms boundary and include at least one recorded cutback. This option creates only a fresh `Step_Trials/GuardedPlan` destination and uses the normal resource gates. It excludes `--carry-halves`, `--early-cutback` and `--alongside`. The optional `--performance-cores` flag retains its existing checks.

The controller validates both plans before reserving, records `planned_grids` by orientation in Start.json and checks each again before launching that worker. The monitor identifies rows as Planned XY and Planned YX. The observed prefix informed the solver schedule, so report it separately from the independent GuardedCutback study.

## Forecast interpretation

The queue and evidence monitor use `pace_estimates`. The historical cost is active elapsed seconds divided by accepted simulated seconds. With at least three observations spanning five minutes, the finish estimate uses 60% historical and 40% recent cost. Samples span up to 30 minutes. Each monitor starts with its own samples and the evidence display accounts for confirmed sleep. A new monitor needs fresh observations. Queue and evidence clocks can therefore differ. A stale receipt, active rejection, pending journal or non-dynamic status suppresses forecasts in the evidence display.

See [measured timing and convergence checks](m6_retry_timing.py.md).

## Separate SevenCutback pair

The [7/24 profile](m6_direct_trial.py.md#sevencutback-research-control) is an explicit future-run option. From a prepared private workspace with the worker environment above, stage the four updated modules `m6_direct_trial.py`, `m6_direct_queue.py`, `m6_step_compare.py` and `m6_retry_audit.py` with their dependencies in a fresh driver directory. Include `m6_member_history.py` and `m6_opening_history.py`. Preserve every previously staged driver and active job. For a directory named `SevenDriver`, first check each orientation.

```text
python -B SevenDriver/m6_direct_trial.py XY --seven-cutback --check
python -B SevenDriver/m6_direct_trial.py YX --seven-cutback --check
```

For a new study only, after both checks pass and prior workers and controllers finish, the Windows paired command is

```text
python -B -u SevenDriver/m6_direct_queue.py --seven-cutback
```

The queue refuses existing or redirected output and uses only `Step_Trials/SevenCutback`. It checks for visible competing controllers and workers in the same working directory before reservation and while starts remain pending. A conflict stops admission. It never kills a worker. Process discovery is local and subject to access permissions, so use a single launcher. Leave any interrupted attempt intact. The usual two-slot and one-minute resource checks apply with at least 10 GiB RAM, 10.5 GiB commit headroom and 24 GiB disk space at admission. Optional `--performance-cores` retains the existing placement checks.

`Start.json` identifies the controller, reservation time, profile and worker digest. A worker checks its reservation when present. `Launched.json` records each child PID and Unix time just before process creation. Compare those times with native receipts and `Exit.json`. A launch marker cannot establish successful startup or completion. Distinguish elapsed time since reservation, elapsed time since each child launch and the recorded `elapsed_dynamic_s` at matched accepted clocks. Record affinity, other load, sleep and recorder differences when attributing any timing change. The older Direct reference predates the expanded recorders.

The pair captures per-axis stderr and writes separate [same-axis comparisons](m6_step_compare.py.md) where a Direct reference is available. It reuses no step schedule. Review the [retry audit](m6_retry_audit.py.md) separately. Missing comparisons or stale output require review. No GUI or scheduler activation is implied.
