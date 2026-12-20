# Reusing accepted M6 subdivisions

[Implementation](m6_substep_plan.py) · [Launch](m6_direct_queue.py.md) · [Evidence](m6_retry_study.md)

A new run can solve a previously troublesome interval directly on its measured time grid. This is an opt-in numerical experiment for a second run of the same M6 assembly, gravity, input and orientation. The script reads the durations of successful subdivisions. It never imports displacements, forces, velocities, material history or a convergence result into OpenSees.

1. Choose a complete 10 ms endpoint for each Direct orientation. Verify the recorded model and the synchronized histories, including all devices, with the input-only worker checks.
2. Partition each 10 ms interval into 128 units. Accept only correctly aligned binary subdivisions up to level seven. Check the clock, iteration count, tolerance and cumulative number of failures and bisections. Reject partial endpoint data. Do not substitute one orientation for the other.
3. Store a fingerprint of the reference, timing schedule and solver profile, plus the adapter digest, on the candidate receipt. The standard forced refinement windows stay off. The separate `planned_grid` field identifies this use of earlier subdivision times.
4. Solve afresh from gravity. At a previously divided interval, start each smaller step at its recorded subdivision depth with the original line search and 24 iterations. Verify each reached clock. The native solver can cut further within its remaining depth and must pass its existing finite-state and rollback checks. Unlisted 10 ms intervals use eight iterations under EarlyCutback or ten under GuardedPlan.
5. Recompute the reference schedule and check the accepted clocks during [comparison](m6_step_compare.py.md). Inspect signed responses, equilibrium, all 40 devices and energy before interpreting performance.

The input check through 2.85 s XY identified 30 previously divided intervals with 72 successful substeps. Through 2.69 s YX it identified 23 with 63 substeps. A dry run of the pinned callback routing with a simulated clock visited 327 and 309 increments respectively. No structural response was computed by this routing test. Skipping a rejected iterate may change the subsequent material state. Timing evidence from isolated components cannot establish full-building equivalence or future runtime.

## Verifying the 10/24 schedule

GuardedPlan reads only the unplanned Direct folder for its own orientation. Within each 10 ms interval, the largest remaining aligned binary interval identifies the next attempted parent. Compare each rejected parent and successive halving with the native journal. Require the recorded start, step length, failure and attempt indices, Newton or subdivision line search, native failure code −3, reported 25 after exhausting the 24-iteration limit, all 40 link flags, 40 nonfinite elements and no nonfinite nodes. Each eventual positive increment must close at the exact child time with consistent bisection, failure and rollback-recovery counters. A mismatch stops planning. This check reads the rejection journal. The full rollback evidence remains in the native scans.

The extra `grid_sha256` covers the selected tick-to-depth sequences. The `journal_sha256` field covers the accepted and rejected CSV fields interleaved in attempted order through the endpoint. Later appends leave both hashes unchanged. The adapter and reference fingerprints also bind the implementation, solver settings and model identity.

The input-only check through 3.31 s XY verified 67 subdivided intervals, 168 accepted leaves and 101 rejected parents. Through 3.45 s YX it verified 66 intervals, 164 leaves and 98 rejected parents. Those counts describe the original Direct histories. A future run can still require extra subdivisions.
