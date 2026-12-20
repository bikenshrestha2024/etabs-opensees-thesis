# M6 Kobe direct integration trial

The question is whether earlier cutbacks and a tenfold change in the displacement-increment tolerance reduce elapsed time at useful accuracy. The full 25-storey nonlinear model has 32 physical supports, 40 nonlinear fluid viscous dampers, rigid diaphragms, 14,800 floor panels, 4,250 nonlinear wall panels, 100 opening hinges, 50 edge beams and the shared header nodes. Its original wall law, confined RC members, braces, damper properties, gravity, damping, record amplitudes and units stay fixed. The 96-mode steel reference supplies hinge demand only. The transient solver advances the physical model directly.

| Parameter | Shared reference | Candidate |
|---|---|---|
| Newmark | γ = 0.5, β = 0.25 | Same |
| Source interval / duration | 10 ms / 40.94 s | Same, all 4,095 samples |
| NormDispIncr / iteration limit | 10⁻⁸ / 48 | 10⁻⁷ / 24 |
| Predetermined refinements | Steps 246, 330 and 331 | Try a full interval first |
| Rejected full interval | Subdivide to depth 7 | Same minimum of 0.078125 ms |
| Recovery | Newton and line search, native rollback checks | Same |
| Verification | Input, time, energy, wall and device history | Same plus a separate matched XY audit |

The [OpenSees test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) evaluates the solution increment. The norm mixes translations and rotations for this system. It does not bound the force imbalance or represent a percentage error in drift. See [Newmark](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html) for the time integration equations. Do not use a forced-success print flag. The full trial inherits every original checkpoint, including energy closure at 3.31 s, 5 s and the end. Its separate policy adapter is active solely in the newly launched process. It restores the driver even on errors. Existing strict result import rules remain unchanged.

## Observed cost and local sensitivity

The following iteration counts are an early snapshot. An exhausted 48-iteration test reported 49 in the failure log. The table charges 48 iterations for that attempt and counts each successful step from Committed_Iterations.csv. These counts omit line-search evaluations, rebuilding and recording, so they cannot predict a runtime ratio.

| History from 2.80 s | Accepted increments | Accepted iterations | Accepted over 24 | Rejected attempts | Exhausted iteration budget |
|---|---:|---:|---:|---:|---:|
| Shared XY to 3.19125 s | 88 | 744 | 8 | 52 | 2,496 |
| Earlier header YX to 3.445 s | 176 | 1,003 | 0 | 99 | 4,752 |

The earlier YX assembly cannot serve as a matched comparison for the new YX. Neither row represents full shaking. The local [opening study](m6_refined_joint.py.md) used prescribed motions to 2.8375 s. The [40-device replay](m6_fvd_clock.py.md) used a separate prescribed-motion test to 2.80 s. Times include concurrent CPU loading.

| Step, tolerance, limit | Seconds | Rejections | Peak free force (kN) | Max matched slip difference (% of reference peak) |
|---|---:|---:|---:|---:|
| 10 ms, 1e-8, 48 | 48.47 | 31 | 104.30 | Reference |
| 10 ms, 1e-7, 24 | 22.40 | 13 | 104.51 | 0.76 |
| 10 ms, 1e-7, 12 | 21.54 | 14 | 104.52 | 0.86 |
| 10 ms, 1e-6, 24 | 20.95 | 6 | 107.44 | 0.64 |
| 5 ms, 1e-7, 24 | 42.61 | 32 | 105.57 | 2.94 |
| 20 ms, 1e-7, 24 | 19.33 | 17 | 136.62 | 15.45 |

The candidate used 13 retries and matched the reference hinge shear within 0.54% of peak. Against the 5 ms trial, the maximum signed slip difference was 3.25% of peak. Large local residuals persisted and their timing changed. Through 2.80 s the strict shared building XY itself had a maximum translational residual of 161.595 kN at 2.715 s and a maximum moment residual of 319.719 kN·m at 2.80 s. Its peak energy gap was 4.3494 kJ against 3,071.81 kJ peak input. A small global energy error does not qualify a local residual.

## Running from the private workspace

For new trials stage [m6_opening_history.py](m6_opening_history.py) beside `m6_direct_trial.py` in the chosen driver directory. The helper must resolve to that sibling file. The preflight and both trial receipts include its SHA-256 in `opening_recorder_sha256` and the output name in `opening_history_file`. The worker checks the helper again at recorder initialization. Preserve older attempts with their original scripts and receipts.

Use the [queue guide](m6_direct_queue.py.md). Run the following preflights in the prepared One_Metre directory. The command requires the existing RevisionDriver, the private M6 dispatcher and the verified SharedPair XY files. Use the Python 3.12 worker with assertions enabled. Set KOBE_REVIEW_WORKER=1 and KOBE_WORKER_REPO to the **same** source tree as the recorded assembly. The 31fe807a910513c219522ccf88ec8f600bf13d2c checkout with the original Windows line endings reproduced the recovery hash for this comparison.

```powershell
D:\condaenvs\etabs_env312\python.exe -B StepDriver/m6_direct_trial.py XY --check
D:\condaenvs\etabs_env312\python.exe -B StepDriver/m6_direct_trial.py YX --check
```

A successful preflight verifies the inputs, assembly identity, shared-demand dependencies and solver code. Only the [matched comparison](m6_step_compare.py.md) can quantify response differences after both runs reach a common time. Compare roof motion, drift, damper demand, wall 405 response, residuals, input work and closure through strong shaking. Repeat against a finer-step benchmark before using this candidate for the other configurations. No building accuracy or speedup has been approved. A 112-run week with two slots permits a mean of three hours per orientation even before reruns and reporting.

## Accepted coupling hinge records

New Direct workers extend the existing grid recorder inside the trial process. Each orientation writes its own [Opening_Shears.csv](m6_opening_history.py.md) with signed shear, slip, work, a slip reversal flag and material tangent at all 100 openings. Time zero is the gravity state. Each accepted dynamic increment adds 100 rows, including smaller steps after rejection. A failed attempt adds no rows. Check the time sequence against the accepted increment log before interpreting a partial file.

The adapter refuses an already active opening recorder or an existing output file. It leaves the original gauges, integrator and retry logic in place. The records identify accepted states around a rejection. They cannot establish the last failed material state or the cause of a convergence failure.

## Concurrent worker option

The [queue](m6_direct_queue.py.md) passes `--alongside` to both workers only when explicitly requested. It changes the launch resource check and preserves the numerical profile above. Each worker requires a fresh, unredirected destination. Default launches require 10 GiB available RAM. Concurrent launches require at least 1.5 GiB available RAM, 10.5 GiB free system commit capacity and 24 GiB free disk space. The worker records concurrent mode, available RAM and commit headroom in the trial settings. The `--check` path returns before checking launch capacity.

See the [response monitor](m6_response_watch.py.md) for checked trial peaks and [saved histories](m6_kept_runs.md) for the early 0.20 s comparison. The separate [hold monitor](m6_reference_hold.py.md) controls only the older reference workers.

## Earlier subdivision for an expensive full increment

The optional `--early-cutback` profile keeps the full 4,094 source intervals and all assembly, damper, rollback and checkpoint tests. OpenSees [NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) tests the solution increment. The limit on the number of tests is distinct from the tolerance. Both profiles keep 1e-7 with print flag zero.

The pinned native routine reads the iteration cap once per recursion level. The new profile gives depth zero eight iterations per algorithm, including any fallback at that same 10 ms duration. The first rejection callback restores 24 **before** the rebuild. Both 5 ms children and all deeper subdivisions therefore use 24, even if further cutbacks occur. The adapter also restores the setting on exit. A rejected attempt must still pass the original clock and finite-state checks. No forced convergence, time skips or change in material parameters is allowed.

The profile is a separate experiment. In particular, ending Newton at a different iterate can change a material's rollback and the entire subsequent trajectory. See the [measurements](m6_retry_study.md), [native control](m6_cutback_control.py.md), [launch procedure](m6_direct_queue.py.md) and [matched comparison](m6_step_compare.py.md). The flag cannot change a loaded worker. An existing worker retains its original controls.


## Separate 10/24 trials

The alternative `--guarded-cutback` needs its own new run. Use the same input-check commands with `--guarded-cutback --check` first. The change limits time spent on a difficult 10 ms Newton attempt to ten outer iterations. The hook restores 24 before the rebuild and on exit. The test remains NormDispIncr at 1e−7. Every rejected interval must still close through validated subdivisions. No step is skipped or forced through. A successful 10 ms step requiring more than ten iterations in Direct could follow a different path here.

With `--carry-halves`, a rejected full step also changes the next interval to two planned 5 ms line-search steps. Continue that practice only if one of those halves needed a further split. This experiment changes sampling and may change response. See [local checks](m6_cutback_control.py.md).

## Direct recorder set

The standard accepted grid now includes [all opening springs](m6_header_records.py.md)
and [both truss levels](m6_member_history.py.md). The trial receipt pins both
helpers. Existing loaded jobs retain their original recorder inventory.
See [the recorder browser](m6_recorder_view.py.md) for live access and signs.

## GuardedPlan input checks

Use a verified study workspace and pass the last completed 10 ms prefix for the same Direct orientation. Examples for the recorded prefixes follow.

```text
python -B -m tools.kobe_recovery.m6_direct_trial XY --guarded-cutback --reuse-through 3.31 --check
python -B -m tools.kobe_recovery.m6_direct_trial YX --guarded-cutback --reuse-through 3.45 --check
```

These checks verify the source, solver settings, journals, clock and synchronized response history. The [queue](m6_direct_queue.py.md) reserves GuardedPlan separately. The worker compares its own per-axis schedule, profile and driver digest with the reservation when present. The receipt records `plan_policy=DIRECT_SAME_AXIS_REPLAY` and a `planned_grid` object. A disagreement stops the trial.

At listed intervals the worker enters the native subdivision routine at the recorded depth, with 24 iterations and the original rollback checks. All other intervals, including the unobserved suffix, start with the guarded ten-iteration Newton attempt. Every rejected trial still invokes the native rebuild. The old material history is never loaded. The earlier Direct run informed the step selection, so these results cannot provide an independent timing benchmark.
