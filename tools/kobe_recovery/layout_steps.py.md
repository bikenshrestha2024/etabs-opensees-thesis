# Bounded Kobe step prediction

The [worker](layout_native.py.md) calls the same pinned native transient solver with the same target clock, dual displacement and mixed residual limits (1e−8 and 0.01), 12 iterations, maximum depth seven, two component paths, device rollback and accepted-state checks. It retains [Modified Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/ModifiedNewton.html) on nominal increments and the original [Newton line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) on subdivisions. The two-interval rule is a project experiment. It is independent of OpenSees algorithm defaults and material calibration.

After two consecutive 10 ms intervals with rejections and at least two accepted substeps apiece, attempt two 5 ms halves directly in each of the next two intervals. Then restore the ordinary 10 ms attempt. A proposed half starts at depth one. Smaller subdivisions can still be requested. Every accepted state must reach its prescribed clock and pass native and independent equilibrium checks. No rejected result is reused. Shorter steps can change the loading trajectory and need a matched refinement comparison.

## Interpreting the logs

Beside each new case, read `XY_steps.csv` for proposed halves and actual counts and `XY_attempts.csv` for raw native attempts. `XY_dual.csv` supplements exhausted tests. The YX files use the corresponding prefix. The pinned recovery layer calls a displacement test by name. The adapter actually installs the dual test before every solve. An exhausted OpenSeesPy 3.8.0 coupon returned raw testIter 13 with a limit of 12 and a 24-entry array. The journal reports the 12th stored pair separately when available. Missing or ambiguous values stay blank. A rejected correction is never an accepted displacement.

The counterfactual `replay(path, through)` reads complete source intervals only. It counts the measured cost of failed 10 ms trials in intervals that actually subdivided and reports the other proposed intervals separately. It does not forecast the runtime after a changed step path.

| M6 control | Through s | Proposed intervals | Observed split matches | Other proposals | Rejected coarse time in matches (s) |
|---|---:|---:|---:|---:|---:|
| XY | 2.58 | 15 | 13 | 2 | 299.83 |
| YX | 2.52 | 14 | 10 | 4 | 199.07 |

These fixed prefix measurements use the fitted cube-grade M6 controls. The baseline native solve times were 3,777.73 and 3,767.32 s. Six proposals would have changed the grid. Future load paths, solver effort, response differences and net saving still need direct measurement. The stopped pilots retained their original stepping rule. The 498.89 s sum of rejected coarse attempts is a measured cost. Net runtime savings remain unknown. A separate one-degree-of-freedom Steel01 smoke test verified the dual rejection journal and the planned 5, 5, 5, 5, 10 ms clock sequence. See the [local joint evidence](m6_joint_recovery.py.md) for an independent higher-drift investigation.

## Source for numerical review

The Applied Technology Council’s [*Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I – General*](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=89), NIST GCR 17-917-46v1 (2017), DOI 10.6028/NIST.GCR.17-917-46v1, §5.2.3, PDF p. 89, discusses adaptive stepping, equilibrium and bounded retries. It does not prescribe this schedule or these absolute tolerances. Use additional convergence checks and time-step refinement before interpreting nonlinear response.

For paired bounded verification, `force_halves` starts with two equal 5 ms solves if no finer split has been selected. All rejection recovery, dual limits, absolute source knots and maximum depth still apply. The default full-length controller is unchanged.
