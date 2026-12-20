# Reusing accepted M6 subdivisions

[Implementation](m6_substep_plan.py) · [Launch](m6_direct_queue.py.md) · [Evidence](m6_retry_study.md)

A new run can solve a previously troublesome interval directly on its measured time grid. This is an opt-in numerical experiment for a second run of the same M6 assembly, gravity, input and orientation. The script reads the durations of successful subdivisions. It never imports displacements, forces, velocities, material history or a convergence result into OpenSees.

1. Choose a complete 10 ms endpoint for each Direct orientation. Verify the recorded model and the synchronized histories, including all devices, with the input-only worker checks.
2. Partition each 10 ms interval into 128 units. Accept only correctly aligned binary subdivisions up to level seven. Check the clock, iteration count, tolerance and cumulative number of failures and bisections. Reject partial endpoint data. Do not substitute one orientation for the other.
3. Store a fingerprint of the reference, timing schedule and solver profile, plus the adapter digest, on the candidate receipt. The standard forced refinement windows stay off. The separate `planned_grid` field identifies this use of earlier subdivision times.
4. Solve afresh from gravity. At a previously divided interval, start each smaller step at its recorded subdivision depth with the original line search and 24 iterations. Verify each reached clock. The native solver can cut further within its remaining depth and must pass its existing finite-state and rollback checks. Unlisted 10 ms intervals use the eight-iteration full-step policy.
5. Recompute the reference schedule and check the accepted clocks during [comparison](m6_step_compare.py.md). Inspect signed responses, equilibrium, all 40 devices and energy before interpreting performance.

The input check through 2.85 s XY identified 30 previously divided intervals with 72 successful substeps. Through 2.69 s YX it identified 23 with 63 substeps. A dry run of the pinned callback routing with a simulated clock visited 327 and 309 increments respectively. No structural response was computed by this routing test. Skipping a rejected iterate may change the subsequent material state. Timing evidence from isolated components cannot establish full-building equivalence or future runtime.
