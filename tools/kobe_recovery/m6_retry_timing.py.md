# Kobe M6 · Why the forecast changed

**The immediate computational problem is repeated failure of full and subdivided steps. The first physical modeling issue to resolve is the wall material assignment.** These findings come from different checks. A correction at a wall joint does not establish that a specific material caused a failed step.

## How long one interval took

The table joins accepted OpenSees clocks to the worker timers for two concurrent 40.94 s histories. Each figure includes solver iterations, line searches, rebuilding the analysis, diagnostics and recording. The one confirmed Windows sleep of 4,299.60 s is excluded. Each 10 ms refers to an equivalent interval of simulated motion.

| Accepted span (s) | XY seconds per 10 ms | XY rejected iterations (%) | YX seconds per 10 ms | YX rejected iterations (%) |
|---|---:|---:|---:|---:|
| 1.81–2.45 | 23.25 | 17.3 | 51.41 | 47.3 |
| 2.45–3.11 | 129.21 | 65.1 | 100.84 | 62.2 |
| 3.11–3.30 | 192.87 | 70.6 | 126.64 | 52.3 |
| 3.30–3.31 | 641.31 | 75.0 | 209.98 | 46.2 |
| 3.31–3.33 | 439.02 | 64.3 | 17.21 | 0.0 |

During 3.30–3.31 s in XY, five unsuccessful trials took 120 outer iterations and six accepted substeps took 40. The total cost was 4.01 wall seconds per outer iteration, compared with 3.57 during 1.81–2.45 s. Iterations per equivalent interval rose from 6.52 to 160. The increase in iteration count explains most of this slowdown. Iteration fractions cannot identify exact time spent in individual native calls.

At 3.3125 s, XY had 3,762.75 equivalent intervals left. Multiplying by the historical 51.28 seconds per interval gives 53.6 hours. The displayed 196.25 hours corresponds to a recent pace of about 393 seconds per interval under the 60% mean and 40% recent weighting. The recent rate is inferred from the rounded display. Each estimate assumes its pace will continue. A strong-motion window can dominate a rolling projection. The two orientations run concurrently.

## Numerical checks before changing the model

1. **Check the rejected attempts and the next accepted states.** Between 2.45 and 3.33 s, all 104 XY and 63 YX rejected attempts reached the displacement test limit and passed the 40-link rollback check. The scan paired both spring ends with an adjacent leading slab rotation on 56 XY and 34 YX attempts. XY also had 13 leading vertical translations and 19 horizontal translations. Inspect the shell transition at nodes 19514 and 18676 and the jamb at 18787 alongside the opening results.
2. **Separate equilibrium from the increment test.** [OpenSees NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) checks a solution increment. Verify free force and moment residuals separately at the controlling equation and time. Check signs, constraint mapping, support sums and recorder clocks. Normalize each residual against a documented local force or moment scale. Investigate sensitivity to step size and tolerance even when global energy closure is good.
3. **Preserve the physical model during the timing experiment.** [NIST GCR 17-917-46v1 §5.2.3](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=89) describes time-step refinement, convergence problems and alternative algorithms. The discussion of typical iteration counts does not prescribe an acceptance limit. Retain 10⁻⁷ for this comparison. The measured successful 10 ms attempts required at most six iterations through 3.33 s, while some substeps required 24. [Line search](https://openseespydoc.readthedocs.io/en/latest/src/newtonLineSearch.html) and rebuilding after rejection both add work. Keep rollback protection with Transformation constraints. See [OpenSees issue 1723](https://github.com/OpenSees/OpenSees/issues/1723).
4. **Verify repeat runs.** GuardedCutback ends a fresh full-step attempt after 10 iterations and allows 24 on smaller steps. GuardedPlan additionally uses the earlier Direct subdivision schedule where verified for the same orientation. Both start from fresh gravity. Compare matched clocks, all-substep peaks, residuals, energy, damper forces, wall strains, opening response and the complete time history. Planned subdivisions have no failure of their own. A changed subdivision path can change the response.

## Measured local speed test

The [OpenSees control study](m6_cutback_control.py.md) exercised 13 gravity-loaded openings under two prescribed histories, three paired repeats, OpenSees 3.8.0. The grid came from the same local history in the guarded control.

| Per suite | Guarded | Guarded with known subdivisions |
|---|---:|---:|
| Accepted increments | 4,261 | 4,261 |
| Rejected attempts | 101 | 0 |
| Outer iterations | 10,164 | 9,014 |
| Median native computation (s) | 6.428 | 5.700 |
| Median elapsed stepping (s) | 7.356 | 6.623 |

The elapsed reduction was **9.96%**. The accepted times, final test norms, signed response, nodal state hashes, work and residual records matched across these controls. This timing excludes obtaining the schedule and applying the preload. No speed factor has been measured for the complete tower. The existing Direct workers retain 24 iterations at all depths. A separate exploratory KrylovNewton substitution changed the accepted grid and work in openings 577 and 829. It was excluded from this comparison.

## Reading the recorders

At the common accepted clock **3.33 s**, the following values describe simultaneous states. Centre drift is the largest absolute interstorey ratio over the 25 storeys for that direction at this instant.

| Case | Axis | Signed support sum (kN) | Relative roof (mm) | Centre drift (%) | Storey |
|---|---|---:|---:|---:|---:|
| XY | X | −28,258 | +218.36 | 0.2938 | 8 |
| XY | Y | +8,314 | −235.08 | 0.3017 | 17 |
| YX | X | +19,208 | −179.81 | 0.2523 | 7 |
| YX | Y | −14,775 | +212.16 | 0.2628 | 18 |

Through this clock the largest individual link forces were +1,514 kN in XY and −1,409 kN in YX, both device 105026. Total signed link work was 273.69 and 265.27 kJ respectively. Subtracting the modeled spring energy leaves estimated dashpot work of 244.20 and 234.07 kJ. Demand and catalogue capacity are separate checks.

The base shear versus roof displacement curve includes inertia, damping and multiple modes. Its shape alone cannot establish yielding. Inspect force versus deformation at the component. XY opening 474 carried about +2,334 kN at +3.757 mm of modeled shear slip. In YX, opening 722 changed from −2,334 kN at −2.189 mm to −1,785 kN at −2.185 mm. That unloading follows the assigned spring law. Actual reinforcement and cyclic degradation still need validation.

## Physical checks in order of priority

- **Walls and frame.** Reconcile the [wall audit](m6_wall_audit.py.md), then verify confinement, bar development, shear limits, hinge regularization and response around openings. See the [frame and wall review](M6_FRAME_WALL_REVIEW.md).
- **Dampers and steel.** Verify each connection, velocity, stroke and force law, investigate inherent damping sensitivity and model buckling if the compression braces can buckle. See the [damper and brace review](M6_DAMPER_BRACE_REVIEW.md).
- **System.** Compare matched complete records in both orientations and across the project suite. Check peak and residual drift at the centre and edges, floor accelerations, member actions, link travel and energy. Follow the response measures in [PEER tall building guidance](https://peer.berkeley.edu/publications/2017-06). Partial Kobe data cannot validate a design, rank all locations or establish collapse capacity.

## Reproduce the timing table

From One_Metre with the integration checkout on PYTHONPATH, run the [read-only timing check](m6_retry_timing.py).

```text
python -B -m tools.kobe_recovery.m6_retry_timing 1.81 2.45 3.11 3.30 3.31 3.33
```

It requires the matched Direct logs and Window_245_345 clock files. The audit uses the iteration count reported by the native test. On exhaustion the recorded test counter is one greater. Accepted increments end in (start, end] and rejected attempts start in [start, end). A missing endpoint, conflicting elapsed time, unmatched number of failures or changing receipt blocks the calculation. Any sleep without a verified record remains in elapsed time.
