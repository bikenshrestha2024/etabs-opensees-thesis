# Storey 13 · Walls, coupling beams and outrigger joints

## Corrected preload and withdrawn trials

The [source model](m6_joint_trial.py) contains both unfactored patterns and already factored gravity. Sum the six components of the latter once, as in [the tower audit](nodal_phases.py). Check every local contribution against the corresponding unfactored vector. Live carries 0.30, roof live 0.00 and the remaining exported gravity patterns 1.00. The basis is this tower's seismic preload card. It leaves the separate service combination unchanged.

At node 4860 the raw live term is −4.00 kN. The export already carries −1.20 kN. The former local helper applied 0.30 again, reducing this term to −0.36 kN. The corrected vertical load is −23.945349372 kN against the earlier −23.105349372 kN. Across 92 affected nodes the correction is −52.675 kN, changing the isolated storey 13 preload from −2,450.04293051 to −2,502.71793051 kN. The full source sum is −290,018.69522315 kN and agrees in magnitude with the frozen tower reaction. These are separate domains.

All earlier local trials using that helper, including the tables below, are archived diagnostics only. They do not establish corrected response, material qualification or time-step convergence. The current M45 cube study uses a 36 MPa unconfined web target in its fitted concrete trial. See [wall fitting](m6_fitted_sections.py.md), [corrected M6 comparison](refined_inverted.py.md), [joint actions](attachment_path.py.md) and the [regression test](../../tests/test_m6_joint_trial.py). Restart from gravity when changing basis.

## Archived wall trials

**Carry the peak-fitted wall forward as a research candidate. Keep the existing Kobe histories as comparison data.** The fastest combination in the small completed cycle was the fitted wall with Krylov–Newton. No larger cycle with the specified link stiffness completed. Two with softer links finished at 5 ms and failed on refinement. A 0.020% local drift cycle cannot qualify the tower at the roughly 0.3% storey drifts already observed in the Kobe trials.

The [five wall alternatives](m6_wall_trial.py.md), [full connectivity check](m6_joint_audit.py.md) and [literature review](M6_CORE_JOINT_EVIDENCE.md) answer different parts of the question. All values here come from new, isolated native OpenSees runs. No live state, tower material or production tolerance changed.

## What changed the result

The archived web matrix peaked at 99.28 MPa in free-lateral uniaxial compression. The project target is 45 MPa. Substituting 45 directly for a damage threshold would leave the peak uncontrolled. The fitted curve gives 45 MPa at strain magnitude 0.002683. The two confined targets are 63.19 and 65.24 MPa. Reinforcement changes from 0.740% each way and 402.72 MPa to 0.838% horizontal, 0.524% vertical and 415 MPa. Confirm actual bars and transverse restraint before using these targets.

**Direct** reproduces the current hybrid. **Matched** corrects the web, covers and bars while retaining the confined FSAM/ConcreteCM middle layer. **Fitted** changes only that middle layer relative to Matched, using plane-stress plastic damage calibrated separately to each confinement target. All three keep external PlateRebar and 600 mm total thickness. Matching one peak leaves unloading, shear transfer, cyclic degradation, softening regularization and strain capacity unresolved.

### Same 1.60 s reversal with Newton

The imposed peak displacement was 0.76 mm in each direction. Values are absolute peaks over every committed point, including gravity. Solve time is the median of three interleaved 10 ms runs. Each 5 ms check ran once.

| Wall | Solve, s | Cut shear, kN | Opening 462 slip, mm | Opening 710 slip, mm | Brace 105007, kN | Link 105009, kN | Free force at 10 ms, kN | At 5 ms, kN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Direct | 7.688 | 7,173.0 | 0.5144 | 0.5199 | 398.29 | 253.64 | 88.308 | 87.627 |
| Matched | 7.710 | 7,033.6 | 0.5004 | 0.5066 | 398.16 | 254.04 | 82.464 | 83.011 |
| Fitted | 7.086 | 6,886.1 | 0.4896 | 0.4960 | 398.25 | 253.64 | 0.000231 | 0.000237 |

Material substitution saved **7.8%** relative to Direct here. The isolated pier tests had shown 1.73–1.81 times the solve speed. The connected model also solves the frame, slab, arms and links. Extrapolating the pier timing to the entire tower would overstate the evidence.

At common signed stations, the largest Fitted minus Matched difference divided by the corresponding absolute Matched peak was 3.03% in shear, 3.21% in opening 462 slip, 1.88% in its jamb beam action, 0.32% in damper 105009 force and 0.023% in brace 105007 force. The same differences for Fitted at 5 versus 10 ms were below 0.03% for those channels, referenced to the 10 ms peaks. The material choice affects responses beyond this time discretization difference. Neither variant supplies experimental truth.

## Why pier 392 needs attention

The peak occurs at the free vertical equation of node 18544 at (11, 6, 46.367) m. This node joins web cells 118353 and 118354 with boundary cells 118358 and 118359. Summing their four vertical end forces and subtracting the applied nodal load reproduced the post-step reaction. The two connection nodes and three opening nodes examined separately stayed within 0.00028 kN of vertical balance during the completed Newton cycles at 10 and 5 ms.

| Case | Step, ms | Time, s | Last displacement norm | Free vertical force, kN | Second angle, rad | Panel local y stress, kPa |
|---|---:|---:|---:|---:|---:|---:|
| Direct | 10 | 0.580 | 4.00 × 10⁻¹¹ | +88.31 | 0.45132 | 211 → 1,822 |
| Direct | 5 | 0.575 | 3.10 × 10⁻¹¹ | +87.63 | 0.45093 | 215 → 1,842 |
| Matched | 10 | 0.590 | 1.56 × 10⁻¹⁰ | +82.46 | 0.46129 | 182 → 1,682 |
| Matched | 5 | 0.585 | 8.41 × 10⁻⁹ | +83.01 | 0.46073 | 185 → 1,723 |

Each time, the second angle changed from the unset value 10 at integration point 1, layer 4 of cell 118358. The other seven sampled points had no second-angle change at that step. The table compares consecutive accepted states. The committed panel stress and re-evaluated in-plane stress agreed at all 3,120 observations. There was no observed jump between those two post-step queries.

[FSAM in OpenSees 3.8.0](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp#L1037-L1147) can switch to the second crack family during commitment. [NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) tests the solution increment. Neither that test nor the solver vector read after return records the trial stress just before commitment. The timing makes the transition a strong lead for this cut. Establishing causality would require recording the trial and committed stresses at identical strains and integrating the difference back to the joint. The coincidence does not identify the cause of a tower rejection or establish physical damage.

## Time reduction with unchanged materials

The second suite alternated [Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) and [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) on the same 10 ms grid. Each entry is a median of three fresh cycles. More iterations can take less time with tangent reuse.

| Wall and algorithm | Iterations | Native solve, s | With sampling, s | Peak free force, kN |
|---|---:|---:|---:|---:|
| Direct Newton | 577 | 7.590 | 7.985 | 88.3085 |
| Direct Krylov–Newton | 791 | 5.748 | 6.136 | 88.3085 |
| Fitted Newton | 561 | 7.207 | 7.580 | 0.000231 |
| Fitted Krylov–Newton | 724 | 4.828 | 5.184 | 0.001398 |

Krylov–Newton reduced the Direct solve time by **24.3%** and the Fitted solve time by **33.0%**. Across shear, both spring forces, both brace forces and both link forces, the largest same-material difference at a common step was 0.0124 kN for Direct and 0.00103 kN or less for Fitted. Differences in the four link and spring deformations stayed below 0.00000009 mm. Krylov retained the Direct imbalance and raised the small Fitted residual. The separate pier screen uses a 0.0001 kN comparison threshold, which even the connected Fitted Newton test exceeded. No pass criterion was relaxed.

### Higher imposed reversal

At the specified link stiffness and a target of 0.060% drift, the following times are the **last accepted times** out of 1.60 s. Blank entries were not run. A shorter failed history earns no speed credit.

| Wall | Newton 10 ms | Newton 5 ms | Krylov 10 ms | Krylov 5 ms |
|---|---:|---:|---:|---:|
| Direct | 0.400 | | 0.400 | 0.260 |
| Matched | 0.230 | | | |
| Fitted | 0.200 | 0.255 | 1.030 | 0.255 |

Direct Newton exhausted 24 iterations. Matched and Fitted Newton at 10 ms first reported force compatibility trouble inside beam 379 at segments 101022 and 101023 respectively. Inspect the member section histories, beam end offsets, slab restraint and local rotations before changing the wall again. Fitted Krylov reached further at 10 ms but lost that advantage at 5 ms. The fixed cut and missing restraint from neighbouring storeys can concentrate demand. These stop points are numerical observations only.

### Do more flexible connections fix the larger cycle?

An additional series compliance halved the axial stiffness of both devices. The table gives the last accepted time at the same 0.060% target. Every 2.5 ms case started again from gravity. The two 5 ms combinations that completed with softer supports were tested at both stiffnesses on the finer grid.

| Material and solver | Half K, 10 ms | Half K, 5 ms | Half K, 2.5 ms | Original K, 2.5 ms |
|---|---:|---:|---:|---:|
| Direct Newton | 0.210 | 1.600 | 0.9125 | 0.2600 |
| Direct Krylov–Newton | 0.260 | 1.200 | | |
| Fitted Newton | 0.200 | 0.255 | | |
| Fitted Krylov–Newton | 1.030 | 1.600 | 0.2550 | 0.2575 |

With softer links at 5 ms, Direct Newton finished with 80.22 kN peak free force and 10,473 kN peak cut shear. Fitted Krylov–Newton finished with 0.00301 kN and 9,235 kN respectively. Both material and algorithm differ. Neither completion survived refinement. Do not soften a connection to get past a rejected step. The physical series stiffness needs independent support.

## Transfer through the joints

The following are separate absolute maxima of the summed vertical end forces within each member group. They occur at different times. Check signed equilibrium at the same instant using the CSV. The slip spring at the midpoint yielded a nearly identical peak of 713.52 kN in both openings under all three small cycles. Its prescribed force plateau can hide differences in slip and jamb force.

| Node | Connected components | Fitted Newton peak vertical actions, kN |
|---|---|---|
| 1304 on B3 | Column, two beam ends, A–B axial brace, B–C FVD, slab | 502.4, 193.1, 213.1, 134.8, 37.4 |
| 1308 on C3 | Beam, B–C FVD, wall, slab | Wall group 307.3 |
| 1312 | Pier, upper arm, slab at opening 462 | Arm 204.8 |
| 16824 and 17031 | Pier, two arms, Timoshenko coupling beam end at each jamb | Coupling ends 765.7 and 765.4 |

**Connection sensitivity.** An additional spring equal to the original series stiffness would halve the effective axial stiffness. With the fitted wall and the same 10 ms loading, reducing both link stiffnesses from 362,478 to 181,239 kN/m at fixed damper coefficient 5,471 and exponent 0.4 reduced the peak axial force in 105009 from 253.64 to 125.00 kN. Column action at node 1304 rose from 502.39 to 553.66 kN. Cut shear fell from 6,886 to 6,660 kN. This is a sensitivity check. Obtain device, brace, anchor and gusset compliances before choosing K. If the supplier value already includes these parts, adding them again would double count compliance.

**Where to spend the next analysis time.** Verify opening detailing, slab participation and axial restraint against cyclic specimens. Add the missing source offsets as a controlled sensitivity, avoiding overlap with rigid arms. Check the local beam 379 section response under both rotations, brace instability and joint panel deformation. Repeat the larger local reversal with realistic boundary histories. Require repeatable post-step equilibrium, axial and slip response, cyclic work and mesh sensitivity before trying a new material in the tower. Then rebuild gravity, check modes, and compare full histories from zero under both orientations and an independent motion. The [evidence review](M6_CORE_JOINT_EVIDENCE.md) links the experimental data and the limitations of each method.

## Reproduction and boundaries

The [joint test](m6_joint_trial.py) uses a storey 13 cut from 45.6 to 49.4 m with 210 nodes and 186 elements. It includes 100 wall panels (70 boundary panels) in areas 13, 614, 367, 392, 496 and 520, 50 selected elastic floor cells, openings 462 and 710 with their 18 replacement components, 12 RC beam segments, two 1100 mm columns, two corotational steel trusses and two axial links. Frame, link and wall tags follow the archived geometry. Slab tags are local. The source offsets, panel-zone flexibility, bond slip and brace buckling are absent. No explicit construction gaps are introduced.

The base fixes all DOFs at 24 cut nodes. The 92 upper nodes share prescribed X, fixed Y and fixed RZ. Vertical motion and the other rotations remain free. The archived cut carried 2,450.04 kN downward with the duplicate live factor described above. This excludes the rest of the storey and loads above it. Gravity uses five increments. The upper X motion is amplitude times sin³(2πt/1.6), with analytic velocity and acceleration via [imposedMotion](https://openseespydoc.readthedocs.io/en/latest/src/imposedMotion.html). The massless cut is driven at a specified rate for the viscous devices. It has no tower mass or structural damping. This loading differs from the projected XY motion used for the isolated wall tests.

Use a fresh OpenSeesPy 3.8.0 process per command with the same private inputs as the [wall trial](m6_wall_trial.py.md). Each run creates a new folder under `Window_245_345/JointTrial`. Use different run names to preserve earlier receipts.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT "Load_Path/Step_Trials/Direct"
python -B -m tools.kobe_recovery.m6_joint_trial $direct --worker-repo $env:KOBE_WORKER_REPO --run-name Native
python -B -m tools.kobe_recovery.m6_joint_trial $direct --worker-repo $env:KOBE_WORKER_REPO --run-name Algorithms --solver-study
python -B -m tools.kobe_recovery.m6_joint_trial $direct --worker-repo $env:KOBE_WORKER_REPO --run-name Series --stiffness-study
python -B -m tools.kobe_recovery.m6_joint_trial $direct --worker-repo $env:KOBE_WORKER_REPO --run-name Fine --refine
python -B -m tools.kobe_recovery.m6_joint_trace $direct --worker-repo $env:KOBE_WORKER_REPO --run-name Trace
$env:M6_JOINT_RESULTS = Join-Path $direct "Window_245_345/JointTrial"
python -B -m pytest -q -p no:cacheprovider tests/test_m6_joint_trial.py
```

Transformation constraints, RCM, UmfPack and Newmark (0.5, 0.25) are common. Gravity uses NormDispIncr 10⁻⁹, the reversal 10⁻⁸, each with 24 iterations. There are no retries. Solve time includes only transient analyze calls. Elapsed stepping also includes response queries. Neither includes assembly or gravity. Timing is hardware and workload dependent. Iterations count accepted steps. A nonzero solver code ends the trial and no failed state enters the CSV. Report.json retains failures, maxima, time and history checksum. History.csv includes gravity at zero, end forces, free forces and moments, balance, displacements and all committed points. Cut shear is minus the sum of base X reactions. Spring slip uses j minus i in global Z. Lengths are in mm in response columns, forces in kN and moments in kN m.

The [panel trace](m6_joint_trace.py) independently repeats the onset of unloading. Panels.csv records the returned system vector component, the reconstructed vertical imbalance, second-angle flag and local layer response at eight Gauss points on every accepted step through 0.65 s. The vector is sampled after analyze returns. No assertion is made about its value before commitment.

The [non-crossing cut](damped_cut.py.md) counts active links and reads their tags from the joint membership. Only connected ends can contribute. The two steel braces stay in their original bay.

For the [inverted-V cut](damped_cut.py.md), replace both 3-BC diagonals by 1204 → 4860 and 1208 → 4860. The existing upper beam node 4860 joins both beam segments, adjacent slab panels and two fluid links. The lower cut nodes 1204 and 1208 retain their original structural members. The driver checks exact member tags and endpoint order against the cut inventory at all three nodes. The two former upper endpoints 1304 and 1308 keep their structural connectivity and lose their damper contribution. No added support, midpoint constraint or steel member changes the transfer. The static end-force sum at a restrained lower node deducts its measured support reaction. The damped driver then adds inertia and Rayleigh terms for the dynamic check.
