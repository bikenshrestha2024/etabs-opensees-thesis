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

## The 25th rejection in each orientation

The first **25 failed attempts per orientation** all reached the 24-iteration limit. These covered 17 original XY intervals and 16 original YX intervals. In the retained corrections, 23 XY and 24 YX attempts included both vertical ends of a shear spring next to the leading slab rotation. The other three comprised two incomplete spring pairs near the twentieth floor and one concentration at wall 477. All 50 matched the 40-device rollback signature. The accepted force series remained finite at every device.

| Direct evidence | Kobe XY | Kobe YX |
| --- | ---: | ---: |
| Original target interval, s | 2.630–2.640 | 2.530–2.540 |
| Failed attempts in that interval | 24, 25 | 23, 24, 25 |
| Failed durations, ms | 10, 5 | 10, 5, 2.5 |
| Attempt 25 start and target, s | 2.635–2.640 | 2.530–2.5325 |
| Final increment norm divided by 10⁻⁷ | 19.8975 | 4.40482 |
| Leading slab rotation | 24626 RY | 24763 RY |
| Adjacent opening and storey | 576 on 22 | 825 on 23 |
| Other spring with both ends retained | 577 | 700 |
| Adjacent spring correction j−i, µm | −0.73326 | −0.14489 |
| Accepted subdivisions, ms | 5, 2.5, 2.5 | 1.25, 1.25, 2.5, 5 |
| Accepted iteration counts | 4, 24, 3 | 3, 4, 3, 24 |

Both 25th rejections occurred during line search. In XY, the corresponding strict shared-joint run completed the 2.635–2.640 s step in 29 iterations under its 48-iteration limit. That supports sensitivity to the iteration budget. The previously accepted histories also differ. At 2.640 s the largest free force was 31.6505 kN in Direct and 31.6199 kN in the reference at the same equation. In YX, wall 369 also appeared at ranks 2 and 6. At the 2.535 s screenshot, the latest failed target of 2.5325 s had been recovered. The original 2.540 s target required another 5 ms step.

### Local mechanisms and limits

[Isolated smooth cycles](m6_header_control.py.md) of 5 mm amplitude on the two opening assemblies produced failed line searches at the observed step sizes. The final corrections decreased slowly. A verified initial-then-current Newton retry at unchanged step and tolerance recovered each isolated step in two iterations. Both springs reversed slip despite continuing jamb motion. These synthetic tests demonstrate how a stiffness change can stall iteration. They do not reproduce the building input or establish that both real springs changed branch. The 576 synthetic correction even had a different sign. The original workers record accepted shear and slip at 474 and 722 only. The updated [Direct recorder](m6_direct_trial.py.md) covers all 100 springs on new runs.

### A separate wall event

XY rejection 21 at 2.570–2.580 s put all 12 retained corrections on nodes touching fourth-storey wall 477. The largest was node 18940 UZ at (17, 6, 14.45) m, −0.272 µm. The stricter run exhausted 48 iterations and had the same 12 locations, order and signs, led by −0.268 µm. Both recovered in two 5 ms steps. No trial section history is available to identify cracking at that wall. Increasing the iteration budget alone does not resolve this event.

A later XY force peak of +164.242 kN occurred at 2.710 s on a step accepted in six iterations without a retry. Node 14662 UZ connects walls 298 and 478. At 2.715 s the strict reference also recorded a peak at this node of +161.595 kN. Comparing peaks at the same clock alone can obscure differences in the timing and location of local imbalances. These records still require an equilibrium review independently of the solver's return code.

## Why the 40.94 s estimates grew

The comparison uses the dynamic clock at each endpoint, with the two orientations running concurrently. Time per 10 ms divides the elapsed seconds by the number of source intervals. Counts use the native warning limit of 24 on rejection, excluding the extra failure count. Line searches can evaluate more than one trial per outer iteration.

| Case | Simulation interval (s) | Real seconds per 10 ms | Accepted iterations | Rejected iterations | Rejected share |
| --- | --- | ---: | ---: | ---: | ---: |
| XY | 0–2.45 | 16.9 | 1,117 | 72 | 6.1% |
| XY | 2.45–2.77 | 127.1 | 414 | 720 | 63.5% |
| YX | 0–2.45 | 23.9 | 1,245 | 432 | 25.8% |
| YX | 2.45–2.64 | 110.2 | 180 | 384 | 68.1% |

For the same prefixes all 497 accepted 10 ms steps took at most six iterations. All 44 rejected 10 ms steps exhausted 24. Three successful smaller steps used all 24. Replacing only 24 with eight on those 44 full failures would remove 704 of 4,564 iterations before any changes to rollback or the subsequent solution. That arithmetic cannot predict savings from a new run.

Both workers consumed about 5.95 CPU seconds in a six-second sample on separate performance cores. Display verification took about 0.2 s per history through this prefix and a warm retry display took about 0.06 s per refresh. The forecast combines the average rate and the rate from recent receipts. The working time for the remainder depends on future convergence. No change was made to the workstation power settings.

## XY attempts 32–42

These seven intervals took 1,191.95 real seconds in total. Of their 334 outer iterations, 264 were rejected. The ten-millisecond intervals starting at 2.78 and 2.81 s are outside that subtotal. The table lists the **largest retained correction** per attempt and the smaller increments that actually reached each original target.

| XY (s) | Attempts | Node and direction | Paired header or wall | Accepted ms | Real s |
| --- | --- | --- | --- | --- | ---: |
| 2.76–2.77 | 32, 33 | 24839 RY, 24721 RY | W37 headers 699 and 700, storeys 24 and 23 | 5 + 2.5 + 2.5 | 241.99 |
| 2.77–2.78 | 34, 35 | 24603 RY, 24744 RY | W37 header 701 on 22, W22 header 575 on 23 | 2.5 + 2.5 + 5 | 215.14 |
| 2.79–2.80 | 36 | 11909 UZ | Slab 217 and walls 484/485 on 24 | 5 + 5 | 103.42 |
| 2.80–2.81 | 37 | 4008 UY | Corner of walls 15/440 on 15 | 5 + 5 | 104.34 |
| 2.82–2.83 | 38 | 23446 RY | W22 header 586 on 12 | 5 + 5 | 99.75 |
| 2.83–2.84 | 39, 40 | 24036 RY, 18659 UZ | W22 header 581 on 17, wall 403 jamb on 2 | 5 + 2.5 + 2.5 | 219.25 |
| 2.84–2.85 | 41, 42 | 24055 RY, 23583 RY | W42 headers 831 and 835 on 17 and 13 | 2.5 + 2.5 + 5 | 208.06 |

### What the slab corrections mean

The eight RY nodes lie 0.5 m toward +X from the header centre and 0.5 m inside the adjacent slab. Every leading node belongs to three slab cells. Each upper half-span has two adjacent slab shells and each jamb has three wall connections. The scans pair both UZ spring ends with the nearby rotation. Seven retain the opposite RY with opposite sign. The [header model](../../components/model/lintel_beam_hinge.py) connects the upper centre arm to the i face and the lower one to the j face to preserve the shear discontinuity. Tying both faces to a common point could transmit shear around the spring.

In isolated mirror controls for 581 and 831, swapping the centre arms moved the larger accepted slab rotation from +X to −X. Under smooth 5 mm excitation at 10 ms the two peak absolute rotations changed from 5.563/1.043 to 1.068/5.544 mrad, with peak shear magnitude 1,682.37 kN in both cases. The 5 ms triangular test went from three retries to eleven. The connection affects where a correction appears. Mirroring did not eliminate the numerical difficulty. The retained building correction is neither an accepted slip nor a measured cracking history.

The [eight-header benchmark](m6_cutback_control.py.md) used fresh local gravity and two synthetic cycles per opening. Median solver times across six repetitions were 4.60343 s with the original policy, 4.05645 s with eight iterations on full attempts and 3.66839 s with the previously accepted substeps. The last approach eliminated 63 local rejections while matching all 2,623 recorded states. This excludes generating the prior grid. The physical model in the running tower was left intact.

### Other speed trials

An isolated storey 2 opening 473 driven by the strict XY prescribed history through 2.80 s gave identical shear, slip and rotation files with the lower Newton limit. Native analysis time was 19.065 vs 16.787 s. Peak free imbalance remained 104.515 kN. A separate trial of Krylov-Newton reduced analysis time further, but missed the 2.515 s subdivision and changed the free residual by 23.25 kN at 2.50 s. Modified Newton reached the 64-rejection guard at 2.70 s. Neither became the default. These replay loads omit global coupling to the rest of the building.

### Translational leaders

The three wall joints have unique coordinates at a 1e-7 m search tolerance. Node 11909 connects two slab cells and four wall panels. Its floor diaphragm leaves UZ free. Node 4008 connects four panels at the orthogonal wall corner. Node 18659 connects two wall panels at the jamb. Neither interior node is on a floor diaphragm. The 12 incident cells had a minimum scaled corner Jacobian of 1 and a maximum aspect ratio of 1.333. No missing node, duplicate panel or disconnected wall edge was identified in those cells. These local checks do not qualify the broader model.

Small, independently rebuilt cuts used the measured Direct XY storey motion. The following comparisons start from local gravity with the original wall law. They compare 24/24 to 8/24 with the smaller increments selected at the indicated interval. They do not impose the full tower's boundary traction history.

* At 11909 the storey 24 west wall cut also rejected 2.79–2.80 s, but its largest correction was at 3620 RX. Two of the first three new launches stopped before the requested split, at 2.7800 and 2.7775 s, with an UmfPack numeric warning. Their accepted prefixes matched the reference through 313 and 312 states respectively. A completed repeat differed by up to 0.0307% in base reactions normalized by reference peaks. Decreasing the iteration cap cannot resolve a linear solve warning on iteration two.
* At 4008 the storey 15 east wall cut rejected 2.80–2.81 s with the largest correction at 19579 UX. Both schedules reached 320 accepted states. Rejections fell from eight to six and native analysis time from 7.767 to 6.911 s. Largest differences were 2.18e−11 kN in base reactions and 1.74e−18 in sampled layer strains. Both retained a 59.86 kN peak free residual.
* At 18659 the isolated storey 2 opening 473 reached 2.840 s from 2.835 s in three iterations with no rejection on that attempt. Two 2.5 ms steps changed the endpoint shear by −1.085 kN and slip by −0.0000682 mm. Peak free force remained 104.40 kN. Subdivision alone did not demonstrate an advantage for this local case.

The original leads are therefore useful places to record more data. They do not justify fixing a free translation, adding a wall support, stiffening the slab or changing concrete confinement. See the separate [subdivision experiment](m6_substep_plan.py.md) for a way to test the time steps with unchanged structural inputs.

### Reproducibility and linear solves

Repeating the isolated west wall cut also exposed large residuals on some accepted steps. Switching to pivoted SparseGeneral did not solve the repeatability problem. Two initial cuts reached 2.80 s. One repeat stopped at 1.760 s and a second produced a residual above 1e260 kN near 2.778 s after factorization errors, tripping the local guard. Exclude those runs from demand estimates. An accepted displacement test by itself cannot validate these states.

[OpenSees uses UmfPack for the sparse system](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/system/Umfpack.html). Its [numeric status 1](https://github.com/DrTimothyAldenDavis/SuiteSparse/blob/dev/UMFPACK/Include/umfpack.h) flags a singular matrix. Neither this code nor a repeated failure time identifies a particular disconnected support. The live XY and YX logs through 49 and 45 rejections respectively contained displacement-test exhaustion, with no corresponding linear solve warning. The same parser identified the singular-system warning in both failed local UmfPack logs.

A second six-pair batch on all eight headers reproduced the 2,623 accepted states and the 63, 63 and zero rejection counts. Median solver times were 4.34482, 3.81118 and 3.43606 s. This repeat supports the local performance result only. Keep both numerical options experimental pending a fresh, independently checked tower comparison.

The unstable local west wall runs concentrated extreme UZ residuals at nodes 3628 and 3629 on wall 3, near the boundary between panel 105730 and web panel 105735. One nominally completed 8/24 repeat reached 7,938.15 kN against a typical 134.04 kN peak. The first two additional planned runs stopped near 2.775 s before the planned 2.79 s split. These local leads differ from tower node 11909.

A planned 24/24 control and a planned 8/24 control stopped at the same 2.775078125 s clock after identical 313 diagnostic samples. Both first encountered the linear warning in iteration two of a 24-iteration line search. The shorter full-step budget and the later 2.79 s split cannot by themselves explain this event.


## Timing the repeated failures around 3.11 s

A measured slowdown occurs when the two active 24/24 trials repeatedly exhaust a 10 ms Newton attempt. For the complete source intervals from 2.45 through 3.11 s, before a Windows sleep interval, the accepted journals and failed solver tests give the following counts.

| Trial | Clock time (s) | Accepted subdivisions and full steps | Failed attempts | Failed at 10 ms | Failed iterations / all | Share |
|---|---:|---:|---:|---:|---:|---:|
| XY | 8,528.08 | 131 | 65 | 48 | 1,560 / 2,398 | 65.1% |
| YX | 6,655.61 | 114 | 48 | 30 | 1,152 / 1,851 | 62.2% |

Before 2.45 s the rejected shares were 6.1% and 25.8%. In the later segment successful 10 ms steps needed at most six iterations. Successful subdivisions needed up to 24. The [OpenSees convergence test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) evaluates the solution increment. An accepted increment still requires separate equilibrium review. Failed attempts can add line searches, recovery and recording time. Iteration share is distinct from elapsed time.

For XY at 3.11 s, failures 69 and 70 led at slab node 24291 RY, storey 19, with paired UZ corrections at W42 opening 829. The norms were about 0.001655 and 0.000002277 against 0.0000001. The original 3.12 s endpoint was recovered with 2.5 + 2.5 + 5 ms. For YX at 3.19 s, the committed force residual reached about −175.2 kN at 14658 UZ and the moment residual +465.9 kN·m at 21165 RZ. They are distinct from the rejected slab rotations. The next 3.195 s state had maxima near 27.1 kN and 9.1 kN·m. A small global energy gap cannot clear those earlier residuals.

With the same accepted grid, a ten-iteration cap could avoid 672 XY and 420 YX rejected iterations in this segment. These counts are conditional. The [13-opening native benchmark](m6_cutback_control.py.md) reproduces the local saving. The next full trial needs fresh gravity, both orientations and common-clock comparisons including all intermediate peaks. Neither moving dampers nor weakening a coupling beam follows from the retry locations. See the [layout comparison](m6_x_bays.py.md), [signed demand check](m6_shared_modal.py.md) and [isolated material candidate](concretecm_candidate/check_rule12.py.md). The installed material was left in place.
