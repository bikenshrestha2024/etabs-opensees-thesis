# NLTHA process in OpenSeesPy: documented sequence, measured speed options

Status: IMPLEMENTED, native full-record validation PENDING. No full-record NLTHA
has completed in this work; nothing here is an engineering acceptance claim.

## Documented analysis sequence (as configured by the repo)

Order follows the OpenSeesPy analysis-object commands
(https://openseespydoc.readthedocs.io/en/latest/src/system.html and neighbouring pages):

1. Gravity preload with the seismic-source factors, then `loadConst`.
2. `wipeAnalysis`, then `constraints Transformation`, `numberer RCM`, `system <solver>`.
3. `test NormDispIncr 1e-6, 40` (strict 1e-7 stays opt-in via `--strict-tolerance`).
4. `algorithm <Newton | NewtonLineSearch | KrylovNewton | ModifiedNewton>`.
5. `integrator Newmark 0.5 0.25` (average acceleration, unconditionally stable for linear systems).
6. `analysis Transient`, then `analyze 1 dt`, with dt bisection (depth 5) on non-convergence.

Walls: E_SFI_MVLEM_3D / FSAM, PEER 2015/12 Appendix B literature materials
(https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html).
Material values remain RESEARCH_TEMPLATE_UNCALIBRATED.

## New opt-in options (defaults unchanged: UmfPack + Newton)

| Option | CLI (`38_DIRECT_EXISTING_NLTHA.py`) | Config key | Behaviour |
|---|---|---|---|
| Mumps matrix solver | `--transient-system Mumps` | `transient_system` | `ops.system('Mumps')`; raises `RuntimeError` if the build lacks it, never silently falls back |
| Primary algorithm | `--primary-algorithm KrylovNewton\|ModifiedNewton` | `primary_algorithm` | Leads at every subdivision depth; other algorithms stay as fallbacks. Same convergence test and tolerance |

Neither option relaxes tolerance, drops a check, or skips a step.

## Measurements (11,097-node model, 2 CPUs, 1.0 s Kobe-window test record, XY)

Mean wall time per accepted step, same model and record, one run each (no repeats):

| Configuration | s/step, steps 1-19 | s/step, steps 20-25 |
|---|---|---|
| UmfPack + Newton (default) | 17.9 | 13.0 |
| Mumps + Newton | 15.3 (-15%) | 11.5 (-11%) |
| Mumps + ModifiedNewton | 15.2 | 7.9 (-39% vs default) |

Mumps and UmfPack gave identical answers in the profiled runs and on a small
elastic transient (unit test, 12 decimal places). Cost per Newton iteration is dominated by tangent
formation plus factorisation (about 6 s of which about 2.2 s is the residual alone), so fewer tangent
factorisations per step is what saves time.

Tested and NOT adopted: SparseSYM (segfaulted), HHT 0.9 (numerical damping changes the
physics; trial inconclusive), Krylov-primary at full record (not run to completion).

## Accuracy statement

The speed options change only how the same nonlinear equations are solved. The 1.0 s
trial still stalled late (t about 0.86-0.99 s) with no NaN or non-finite state, so remaining
non-convergence is a Newton problem, suspected FSAM wall state (unconfirmed). Wall panel
state cannot be read (`RCPanel` response names unsupported for 7000 elements), which blocks
confirming it. Run the real matched Soil C record on the workstation
(`--event Kobe --variant-id M0`) before any claim.
