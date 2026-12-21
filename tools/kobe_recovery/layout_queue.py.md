# Archived full Kobe queue and research results

**Earlier assignments only.** This queue retains the original diagonal devices for reproducibility. To install the selected M2, M4 or M6 inverted V legs, use the [isolated native worker](layout_native.py.md) with `--inverted`. Its dedicated output directory keeps the two studies separate.

Open `One_Metre/Fitted_Kobe/Batch.html` for [all fourteen cases](layout_batch_view.py.md). The [desktop monitor and both Studio projects](m6_direct_view.py.md) can link this page. Each orientation starts with the already active M6 cube-grade run if present, followed by M0 through M5. This gives seven models in each orientation. Each history uses the full 40.94 s pair. The X and Y component maxima in a row need not occur at the same time. Keep the earlier elastic screen separate.

## Stopped Kobe pilot snapshot

The user stopped the queue with no complete records out of 14. M0–M5 did not start transient analysis. Both M6 histories predate the [free-wall reaction guard](layout_native.py.md) introduced after the [isolated stress check](m6_joint_reform.py.md). These partial maxima describe unequal intervals. They cannot support ranking or final design.

| M6 | Last s | Accepted substeps | Rejections | Dynamic wall time (s) | Signed peak roof X/Y (mm) | Signed peak base X/Y (kN) | Peak centre drift X/Y (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| XY | 2.580 | 297 | 39 | 4192 | −76.09 / +110.92 | +23289 / −18293 | 0.1174 / 0.1642 |
| YX | 2.520 | 291 | 39 | 4174 | +73.32 / −86.78 | −25782 / +18101 | 0.1159 / 0.1335 |

The frozen stop notices reference the original progress digests. Keep the pause flag and all partial files. Starting a new analysis requires separate output space. Each completed case must also provide a matching `Wall_Balance.csv` for every positive substep. The queue holds older full records that lack this evidence.

## Running in the private workspace

Use a dedicated Python process with the reviewed checkout on `PYTHONPATH`, the previously verified native checkout in `KOBE_WORKER_REPO`, and the private inputs described in the [worker guide](layout_native.py.md). The startup probe checks all 14 assignments in a disposable process. Do not use optimized Python. From `One_Metre` run the following commands for a read-only inspection and then a continuous queue, respectively.

```powershell
$env:KOBE_REVIEW_WORKER = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMBA_NUM_THREADS = '1'
python -B -u -m tools.kobe_recovery.layout_queue
python -B -u -m tools.kobe_recovery.layout_queue --run
```

Use the same interpreter, account, permissions and directory as the workers. The supervisor uses a single exclusive writer lock. A second supervisor cannot write alongside the first. A live worker must have the matching PID, interpreter, directory, module and arguments. M6 can also use the original [cube-grade worker](m6_fitted_kobe.py.md). Its accepted samples and solution procedure remain untouched. Read `Batch.json` for the last refresh and supervisor PID. The dashboard can remain open with a stopped supervisor, so check the timestamp.

No worker is launched over an occupied or redirected directory. Failed, interrupted or inconsistent evidence holds dispatch. Inspect the specific failure and keep the original data. Starting the command again rechecks existing records. It cannot recover an in-memory nonlinear state after power loss. Use `Fitted_Kobe/Batch.pause` to defer new dispatch. Removing that flag allows dispatch again while the supervisor is alive. The flag leaves existing workers running. Hibernation preserves processes subject to successful Windows recovery. Pauses can distort wall-time estimates.

## Scheduling and completion

Only one new worker may start in a polling cycle. The queue waits during assembly and gravity and allows up to one transient worker per orientation. The observed native memory footprint motivated 8 GiB available RAM before launch plus the existing 10.5 GiB commit margin and 24 GiB free storage checks. These local resource choices have no engineering significance. No OS scheduling or power policy is changed.

The solver must complete every input interval, preserve the endpoint, and pass the energy, motion, history and equation checks at 3.31 s, 5 s and 40.94 s. An intermediate accepted sample, elapsed time estimate, elastic result or failed run does not qualify. Keep inspecting joint response and discretization independently. Solver completion alone cannot establish physical validation.

With two fully occupied slots, 14 × 4,094 intervals over seven days at eight powered hours per day allows about **7.03 wall seconds per 10 ms per worker**, including overhead and retries. This is a planning scenario. The observed early M6 pace already exceeds that budget. Use the actual logs and [step-policy comparison](layout_steps.py.md) to update estimates, allowing for layout differences, sleep and changing convergence cost.
