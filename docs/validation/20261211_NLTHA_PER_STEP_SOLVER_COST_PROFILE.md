# Per-step solver cost of the baseline NLTHA model

Date 2026-12-11. Diagnostic only; runner, model and solver settings unchanged. Model: baseline YX, 11,097 nodes, 14,262 elements, `nonlinear_walls` on, Newmark 0.5/0.25, UmfPack, `dt` 0.01 s. Container: 4 cores. Measured at t = 0.05 to 0.1 s, where the response is small, so later steps with yielding will cost more.

Method: after gravity, the same state was stepped with several analysis settings, three steps each (OpenSees reverts nothing; `FixedNumIter` commits non-converged steps, which is fine for timing only). Wall time and process CPU time were both recorded.

| Setting | Wall time per step (s) | Iterations |
|---|---:|---:|
| Real config (NormDispIncr 1e-6, up to 40) | 11.1 to 11.9 | 2 |
| Newton, exactly 1 iteration | 6.1 to 6.3 | 1 |
| ModifiedNewton, exactly 1 iteration | 5.9 to 6.4 | 1 |
| ModifiedNewton, exactly 3 iterations | 13.2 to 14.6 | 3 |
| Newton, exactly 3 iterations | 16.4 to 17.0 | 3 |
| SparseGeneral `-piv`, Newton, 1 iteration | 8.7 to 10.4 | 1 |
| UmfPack with AMD numberer, Newton, 1 iteration | 7.3 to 7.7 | 1 |

## Reading (derived by subtraction, so approximate)

- An extra ModifiedNewton iteration (no new tangent) costs about 3.7 s: element state update and residual, plus a back-solve that is small by comparison.
- An extra Newton iteration costs about 5.2 s, so forming and factoring the tangent is about 1.5 s per iteration.
- The remaining 0.9 s of a one-iteration step is per-step overhead (integrator, mass and damping terms, commit).

For the real two-iteration step of about 11.3 s: element state update and residual about 7.5 s (66 %), tangent formation and factorization about 2.9 s (26 %), overhead about 0.9 s (8 %).

- CPU time equals wall time in every run: the solve is **single-threaded**; three of the four cores are idle.
- UmfPack with the RCM numberer, the current setting, is the fastest of the three linear-solver and numbering combinations tried. The linear solve is not the bottleneck.
- The element state update dominates. Which element types dominate it was not measured.

## What this does and does not support

- Changing algorithm to ModifiedNewton would save at most about 1.5 s on a 11.3 s step (about 13 %) before counting extra iterations it may need; not recommended without a convergence test.
- The second iteration (about 5 s) is the convergence check. Loosening the tolerance would change results and is a modelling decision, not a speed fix.
- Real gains come from running independent cases in parallel (two orientations, or several records, each about 5 GB), not from this solver.
- Not done: per-element-type timing, fibre/integration-point counts, and a test of the runner's adaptive step rules.
