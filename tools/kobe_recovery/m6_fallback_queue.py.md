# Conditional M6 reversal retries

This Windows dispatcher runs a fresh 40.94 s diagnostic from gravity only for a SharedPair orientation with verified terminal nonconvergence. It keeps the shared joints, original wall law, verified 96-mode demand, FVD sizing and convergence limits. It passes `--edge --shared --reversal-fallback` to the [history driver](history.py.md#optional-reversal-diagnostic). The driver reads SharedPair inputs and writes under `One_Metre/M6_Edge_Kobe/Load_Path/FallbackPair`. No accepted prefix is reused.

## Stage and check

1. Use the project Python environment in `One_Metre`. Set `KOBE_WORKER_REPO` to the absolute reviewed checkout. Copy `history.py`, `modal.py`, `m6_checks.py`, `m6_joint_checks.py`, `m6_newton_probe.py`, `m6_opening_history.py`, `m6_live.py`, `m6_studio.py`, `m6_results.py`, `m6_locations.py`, `m6_end_transfer.py`, `m6_joint_report.py`, `m6_recovery_report.py`, `m6_publish.py` and `m6_fallback_queue.py` from `tools/kobe_recovery` into a fresh `FallbackDriver`. Every staged Python file must match its checkout copy, including any extra reporting scripts.
2. Prepare FallbackPair with its own `Layouts/M6`, `Modal_96`, `Sizing`, `Maxwell_Check.json` and two Studio projects. Both `Pair.json` and `Queued.json` must contain `{"XY":"XY","YX":"YX"}`. The queue checks the Studio identity, .ospj and .osmodel file hashes, source model, screen, shared gravity and demand evidence. The modal demand, selected screen, sizing plan and Maxwell check must match SharedPair.
3. Run [the local gate](m6_reversal_gate.py.md) to generate `Controls.json` with `eligible` set to true and `histories` containing the SHA256 digests of exactly `../Reversal829_recovery/History.csv` and `../Reversal829_recovery_smooth/History.csv`. These local tests establish eligibility for a solver comparison only.
4. Run `python -B FallbackDriver/m6_fallback_queue.py --check` for a read-only check before starting the queue. Omit `--check` to run the dispatcher. It takes an exclusive admission lock. It refuses existing attempt folders, case logs or a prior `Dispatch.json`. The second check immediately before launch revalidates both the worker slots and the initial fingerprints.

The fingerprint record also covers the repository stepper and energy recorder, the private `paths.py`, `edge_report.py`, `Layouts/M6_Direct_Verified.json`, the parent directory's regular-model scripts, and the native M6 driver and coupling-demand script in `Export5_RC_Detailing`. Keep these inputs and the staged scripts unchanged while the queue waits.

For the GUI and both Studio editions, run `python FallbackDriver/m6_studio.py --fallback` once after preparing the inputs, followed by `python FallbackDriver/m6_live.py --fallback --watch`. Set PYTHONPATH to the absolute One_Metre folder and KOBE_REVIEW_WORKER to 1. Run `python FallbackDriver/m6_live.py --fallback --gui` for the project window. Both Studio files expose the same local results page. OpenSeesPy alone advances the domain. No additional worker is needed in either Studio. The queue is conditional, so an ETA begins only after positive accepted increments. See [the recorded actions](m6_opening_history.py.md) for interpreting signed spring work and the extreme-residual warning.

## Admission and evidence

Both SharedPair workers must be terminal and their PIDs gone. Each PeakPair worker must have accepted a positive step or reached a terminal state with its PID gone. The candidate failure must match its case, model, demand, sizing and committed clock. The queue checks the final four rejected methods, code −3, exhausted iteration limits and final full-domain scan against the native failure message. An assembly failure, energy or recorder error, absent worker, or interrupted history cannot qualify.

The dispatcher checks every 30 seconds and starts at most one worker per check. It admits a worker only with fewer than two active history workers, at least 10 GiB of available RAM and at least 10 GiB of available Windows commit. A companion must first accept a positive step with matching source fingerprints. These are admission checks. They cannot reserve memory against subsequent use by other applications.

| Status | Meaning |
| --- | --- |
| Waiting | A preceding run, startup or resource check holds the slot. |
| READY | Read-only admission check passed. |
| Skipped | The corresponding SharedPair run already completed the full record. |
| Blocked | Missing, inconsistent or ineligible evidence prevents admission, or a worker exited without a terminal state. |
| Launched | A fresh process started. |
| Startup failed | Process creation failed or no positive step was recorded before exit. |
| Exited | Inspect `Progress.json`, the exit code and accepted histories for the solver outcome. |

Read `Dispatch.json` for each case's status and reason, then inspect `Accepted_Algorithms.csv` and the rejection scans to determine which method was used. Maxwell rollback can force subdivision before a same-step retry. A completed clock alone cannot demonstrate physical accuracy, energy closure or engineering acceptance.
