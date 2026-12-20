
# M6 full-duration driver

See [the study guide](M6.md). The `--edge --shared` option only admits M6 with the shared-node demand, revised damper evidence and a separate 96-mode input tree. Use the same frozen driver for both orientations. The original layout remains available separately. The recorder writes signed end actions after each accepted step and identifies the free force and moment peak locations. Do not mix these data with the correction vector returned on a rejected iteration.

## Optional reversal diagnostic

Use the staged one-metre study environment and set `KOBE_WORKER_REPO` to the absolute path of the reviewed checkout containing the M6 reversal stepper. In a separate diagnostic workspace, give each orientation a fresh destination outside both input trees. Example commands for XY follow. Replace XY with YX in the arguments and path for the other orientation.

```text
python history.py M6 XY Reversal/Shared/XY 96 --edge --shared --reversal-fallback
python history.py M6 XY Reversal/Peak/XY 96 --edge --shared --peak --reversal-fallback
```

The first reads `M6_Edge_Kobe/Load_Path/SharedPair`. The second reads `PeakPair` under the same parent, including its separate compression peak fit. Both retain the selected study's geometry, materials, sizing, verified modal demand and 40.94 s Kobe target. Before assembly the [native Newton probe](m6_newton_probe.py.md) checks the installed engine's actual correction sequence on a disposable spring and clears that domain. Stage the probe alongside the driver.

[OpenSees Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) with `-initialThenCurrent` uses the initial stiffness on the first iteration and the current tangent afterward. Choose exactly one control for a fresh diagnostic output.

* `--reversal-fallback` starts each full interval with ordinary Newton. After a safe rejection it retries with the initial tangent on the first iteration, then uses line search. A Maxwell rollback takes priority. On a reduced step the initial tangent is tried first only if the largest prior correction uniquely identifies rotation about Y at one of four re-entrant slab corners and the previous attempt used a different method. All other subdivisions keep line search first.
* `--initial-then-current` starts every interval and subdivision with the initial tangent on the first iteration, then uses line search. Give this comparison a separate output directory.

Omitting both controls retains the original retry sequence and output location rules and skips the probe. A recognized Maxwell rollback still forces an immediate cutback when depth remains. The strict `NormDispIncr` test stays at 1e-8 with 48 iterations. See the [retry rules](../../docs/source/components/nonlinear_time_history/runner_and_gui.py.md#kobe-study).

The assembly scope sets `diagnostic_only`, names `input_study`, and records the primary algorithm, exact native arguments, recovery policy and source hashes. With `--reversal-fallback` it also records `fallback_algorithm` and its arguments. `NewtonInitialThenCurrent` is the receipt label for the two native arguments. Read `Accepted_Algorithms.csv` alongside `Committed_Iterations.csv` by committed time. Each positive accepted step, including subdivisions, has a method and tolerance. Rejected attempts retain their own algorithm in the rejection history and scans. Check that the source hashes and selected inputs match within each pair. A change in convergence alone cannot establish physical accuracy or engineering acceptance.
