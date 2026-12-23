# Convergence of the nonlinear building runs

23 December 2026. Research evidence on isolated wall panels, not design approval.

**Status: open.** The new solver order below helps single wall panels. It did not remove the rejected steps of the building. See [building runs](#building-runs).

## Single wall panels

**Finding.** The stiffness matrix of `E_SFI_MVLEM_3D` has no terms that link axial force and shear. The forces of the element do have that link, because the FSAM panel couples them. Plain Newton then corrects only part of the error in each iteration. A smaller time step does not add the missing terms.

`tangent_check.py` compares the element stiffness with the derivative of its force, for a 1.0 × 1.5 × 0.6 m panel:

| State | Link in the OpenSees matrix | Link in the force, kN/m | Error kept per Newton iteration |
|---|---|---|---|
| 0.021% shear | 0 | −1,526,000 and −1,866,000 | 29% |
| Reversal at 0.20% shear | 0 | −4,509,000 and −2,781,000 | 82% |
| 0.31% shear | 0 | −2,748,000 and −1,427,000 | 97% |

The source agrees: `getTangentStiff` uses the terms D00, D11 and D22 of each panel only ([OpenSees source](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/mvlem/E_SFI_MVLEM_3D.cpp)).

**Change.** `recovery_strategy: KRYLOV_ONLY` starts every step with Krylov–Newton on the current stiffness (up to 100 iterations), then Krylov–Newton on the initial stiffness (up to 300). Only then is the step halved. The convergence tolerance is the same for every attempt and is not relaxed. Material and element properties are unchanged.

`compare_solvers.py` cycles three panel sizes at 0, 3 and 6 MPa axial stress up to 2% drift, with a sliding top and a tolerance of 1e-6. Results are in `Panel_Results.csv`.

| Sequence | Panels that finished |
|---|---|
| Newton first (used until now) | 1 of 9 |
| `KRYLOV_ONLY` | 9 of 9 |

## Building runs

M1, Kobe, YX, designed reinforcement, buckling braces, tolerance 1e-7 and `KRYLOV_ONLY`:

- The run was smooth to 2.45 s. The first rejected step started at 2.45 s. With the older Newton-first order it started at 2.44 s, so the new order did not delay it.
- One step after 2.67 s took 37 minutes. The last change stalled between 1.4e-7 and 6e-7, whatever the step size. The run later went on and stood at 3.07 s when this page was written. It is not a completed record.

**What happens at that time.** In both YX runs the first hinged coupling beams yield at 2.43 s, one or two steps before the first rejected step. The shear hinge drops from 1.4e8 kN/m to its yielded stiffness.

**Comparison without hinged coupling beams.** A diagnostic run of the same M1 YX case used wall elements for the coupling beams. This came from a missing setting in the diagnostic script and was not planned. The step at 2.45 s converged in 9 iterations and no step was rejected up to 2.66 s. The step from 2.66 s was then rejected. After one halving it advanced to 2.665 s and needed further cuts. The run was stopped there to free memory for the full model. At 2.45 s, 227 of 17,000 wall panels were cracked, 6 carried crack friction and none was at the friction limit.

**Which joints held up the steps.** The M1 YX run was repeated to 2.7 s with one table row per rejected attempt. When this was written it had reached 2.67 s with four rejections.

| Step from (s) | Joint that moved most | Height (m) | Member at that joint |
| --- | --- | --- | --- |
| 2.45 | 14603, vertical | 79.05 | Shear hinge of spandrel 454 |
| 2.56 | 14567, vertical | 90.45 | Shear hinge of spandrel 824 |
| 2.57 | 14751, vertical | 44.85 | Shear hinge of spandrel 586 |
| 2.58 | 14591, vertical | 82.85 | Shear hinge of spandrel 576 |

No wall panel was at the worst joint in any of the four. Each step passed on the next attempt, with the initial-tangent Krylov method, the full 0.01 s step and the same tolerance. Spandrel 454 had reached its 1095 kN capacity at 2.43 s. Its force began to fall in the rejected step, so the hinge was changing from its flat plateau back to its very stiff unloading line.

**M6 XY stop at 2.54 s.** The first rejected step of the damped M6 run ended the run. All 40 dampers reported NaN after the rollback, and the runner had no recovery for this. Joints and all other elements were finite. The largest correction was at joint 14631 (z 12.0 m), which belongs to wall panels and one linking element. The recovery is now connected ([guide](../../source/components/nonlinear_time_history/building_exploratory.py.md#rejected-steps-in-models-with-fvds)) and tested on a small damped model. M6 will run again from zero.

**Reading.** There seem to be two causes. The rejections from 2.45 to 2.58 s in YX sit at coupling-beam hinges. They cannot explain the rejection at 2.66 s in the model without them, close to the 37-minute stall of the full model. The walls remain the suspect there. The wall part is not proven, because the two models also respond differently. In XY with the Newton-first order, steps were rejected from 2.31 to 2.34 s, before the first hinge yielded at 2.52 s. The wall stiffness error is a likely cause there.

**Crack friction.** The wall material has a real force jump when a sliding crack opens ([check](../../source/components/validation/crack_friction_check.py.md)). The comparison run gives no sign that it caused the stop at 2.45 s. It is not ruled out for the stall after 2.66 s or later in the record.

**Next test.** Change only the coupling-beam hinge law and repeat the window from 2.4 to 2.7 s. No material, friction value or tolerance was changed.

**Limits.** The panels use the PEER 2015/12 test-specimen materials and no neighbouring members. They show that the solver sequence matters. They do not prove that a full building record finishes.
