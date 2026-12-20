# M6 Kobe retries and residuals

## What the logs show

Snapshot on 20 December 2026. These are partial histories of the 40.94 s optimized shared-joint trials. The recorded clocks here end at **2.520 s XY and 2.415 s YX**. The [live monitor](m6_response_watch.py.md) continues beyond these samples. Neither a solver retry nor target recovery determines structural performance.

Both orientations use 32 physical supports, 40 viscous links and 100 coupling-beam shear springs. The solver starts at 10 ms with a displacement increment tolerance of 10⁻⁷ and 24 iterations. It halves the interval on rejection and uses line search. The source model and worker settings were left in place.

| Accepted histories at these cutoffs | XY | YX |
| --- | ---: | ---: |
| Accepted increments including subdivisions | 265 | 254 |
| Attempts rejected before each cutoff | 13 | 13 |
| Reached the rejected target by cutoff | 13 | 12 |
| Largest retained correction at a slab RY | 13 | 13 |
| Unique adjacent header with both spring-end UZ entries in the same scan | 12 | 13 |
| Peak absolute unbalanced force component, kN | 155.46 | 70.26 |
| Peak absolute unbalanced moment component, kN·m | 317.16 | 174.48 |

The attempt starting at 2.410 s in YX reached 2.415 s before its 2.420 s target. Further retries starting exactly at the cutoff are outside this snapshot. Each of these 26 earlier rejections had a [displacement test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) above its limit after 24 iterations, followed by a native −3 return. The post-failure counter read 25. Attribution for each attempt uses the [audit](m6_retry_audit.py.md), the first 12 ranked correction entries and a model-specific equation map. Translation and rotation magnitudes have different units.

### Slab rotation and shear spring

Both directions led at slab node 23446 RY near storey 12 header 586. In XY the attempt from 2.420 to 2.430 s had a relative vertical correction at the spring of −0.15816 mm. In YX from 2.330 to 2.340 s it was +0.12424 mm. Those are trial corrections. No full history of accepted slip for header 586 was captured. The neighbouring slab rotation alone cannot distinguish a slab mechanism from movement imposed by the adjoining beam.

The [isolated 586 experiment](m6_header_control.py.md) used the staged section and two synthetic motions, with and without eight slab cells. The large triangular reversal produced alternating Newton corrections with or without the slab. An uncapped linear spring removed the rejection but raised the peak force to several times the original value. It is not a replacement for the nonlinear spring. The local mechanism is consistent with a branch change during reversal. The building scans retain insufficient iteration history to prove an identical cycle.

For the eight large nonlinear local cases, ordinary Newton completed none, a single [line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) retry at unchanged step completed one, and [initial-then-current Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) completed all eight after [verifying the installed flag](m6_newton_probe.py.md). The local controls omit the full driver's bisections. Step refinement still changed signed work by up to 5.32%. Keep this alternative confined to diagnostics until tested against matched building responses, including energy, residuals, drifts and device forces.

### Accepted residuals need a separate check

At 2.380 s XY accepted a 10 ms step in six iterations. Its displacement norm was 1.42252 × 10⁻⁸. The post-commit free-equation residual reached **+155.460494 kN at node 125 UZ** and **−317.157566 kN·m at the storey 1 master RZ**. The [OpenSees printB implementation](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/interpreter/OpenSeesCommands.cpp) forms the unbalance, whereas NormDispIncr checks the solution increment. The tighter shared-joint XY reference produced +155.460462 kN at the same node. The tolerance change alone cannot explain that peak. Original YX used different attachments and is excluded from the matched comparison.

Node 125 joins walls 405 and 429, header 474 and the slab. At 2.38 s wall 405's recorded bottom Fz was −339.853 kN. Panel 118477 contributed −1.466 kN at node 125. Neither quantity is the assembled free-equation residual. The [wall 405 replay](m6_wall405_replay.py.md) explained earlier peaks at 2.13, 2.28 and 2.32 s in the strict reference but did not reproduce the 2.38 s jump. The leading vertical residuals at 2.37, 2.38 and 2.39 s occur at nodes 18807, 125 and 225. All three connect to wall 429. Future recording should cover individual actions at these joints, section states in 429 and the header spring ends. The current recordings cannot isolate the responsible member. YX's 2.350 s peak is at node 12647 UZ on wall 238.

### Devices and energy

The 40 post-rejection global-force readings matched the known [rollback signature](../../docs/source/components/nonlinear_time_history/failure_evidence.py.md) at each of the 26 attempts. All 40 accepted basic forces were finite throughout the checked samples. This distinction separates a rollback artifact from an accepted-state device result. Device capacity and hardware qualification remain separate. Integrated link work includes elastic storage. Low global energy error cannot rule out a local residual.

At the same cutoffs, [replaying each recorded slip](m6_hinge_replay.py.md) through the staged materials for openings 474 and 722 reproduced all 1,038 recorded shear values. In XY, 722 entered its flat shear branch by 2.51 s. This check verifies recorded response given slip and cannot substitute for a trial-state history of the other 98 springs.

## Follow-up at the first-storey opening 722

After the snapshot, XY attempt 289 at 2.540 s failed to reach 2.550 s. The displacement increment norm was 4.55261 × 10⁻⁴ after 24 iterations against 10⁻⁷. The largest retained correction was at slab node 22167 RY. The two vertical corrections at the spring ends differed by −0.198497 mm. The building subsequently accepted the following states.

| Time (s) | Spring slip (mm) | Shear (kN) |
| ---: | ---: | ---: |
| 2.540 | −0.227753 | −2,333.958 |
| 2.545 | −0.227513 | −2,300.328 |
| 2.550 | −0.227261 | −2,265.082 |

A prescribed series control at the same reversal showed a zero loading tangent followed by a steep unloading tangent. Plain Newton exhausted 24 iterations for the 10 ms target and also for the first 5 ms target. Line search needed three iterations at the first reversal and initial-then-current Newton needed two. The successful local solutions matched accepted shear and balanced the two springs within 5 × 10⁻¹³ kN. The input uses measured shear and slip. This supports a local reversal mechanism but cannot prove the complete tower followed the same iteration path.

The history leading into a reversal matters. When the local series model used the looser displacement test throughout the prehistory, the plateau shear at 2.54 s still matched, yet local slip differed by 5.59 µm and the springs were out of balance by 3.92 kN. These numbers belong to the isolated control. The [replay](m6_hinge_replay.py.md) now checks slip and equilibrium along with shear and uses a tightly matched starting state.

## Reproduce the investigation

Use the [display instructions](m6_response_watch.py.md), the [header control](m6_header_control.py.md) and the [direct replay](m6_hinge_replay.py.md). Actual files, signed histories and application project paths stay in the private workspace. The audit reports live evidence through the current accepted receipt. To reproduce the fixed counts above, restrict each orientation to the stated cutoff, filter rejections by start strictly before the cutoff and compare each original target to that cutoff with a 1 ns allowance. Never mix the old held histories with current trials.
