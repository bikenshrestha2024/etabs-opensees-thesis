# M6 full-step Newton cutback control

[The benchmark](m6_cutback_control.py) times two Newton iteration budgets on three isolated shared-node headers by default. The [eight-header XY suite](#xy-rejections-32-through-42) adds local gravity and accepted-grid replay. Both read staged Direct input files and build only the small native domain. Run in a **separate process** because OpenSees wipes that process's domain between trials.

## Reproduce the comparison

From the repository root, set `$direct` to the private Direct directory containing both XY and YX. Set `$newOutput` to an unused directory outside those two input folders. Use a native Python environment with OpenSeesPy and the model dependencies.

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
python -B -m tools.kobe_recovery.m6_cutback_control $direct $newOutput --repeats 6
$env:M6_CUTBACK_RESULTS = $newOutput
python -B -m pytest -q tests/test_m6_cutback_control.py
```

Each suite has an optional environment variable for its private receipt check. The remaining tests require neither private inputs nor a native solver. One to twelve repetitions are supported. The run reverses the order of the policies on alternate repetitions. Expected OpenSees warnings report deliberately exhausted attempts. A completed comparison writes `Results.json` last with source and CSV hashes. `Summary.csv` reports peaks, signed work and timings. `Accepted.csv` includes every accepted substep. `Attempts.csv` includes every attempt, native counter, actual number of tested increments and norm sequence.

## What changes

[The existing header control](m6_header_control.py.md) verifies the staged model and demand fingerprints and builds two Timoshenko halves, a nonlinear vertical shear hinge, six connection arms and eight thin floor cells. Headers 576 and 586 use XY inputs and 825 uses YX. In every case the right jamb follows 0, +5, −5, +5 and 0 mm over four 0.4 s legs. The first history is triangular. The second uses half-cosine ordinates at each 10 ms knot. Substeps interpolate the same Path. These prescribed displacements are synthetic. The earlier 576 and 825 rejection controls used smaller nominal steps.

The baseline uses Newton at 10 ms with NormDispIncr tolerance 1e−7 and limit 24. The candidate changes only the primary 10 ms limit to 8. A failed attempt must return −3 at the committed clock with identical nodal displacement, velocity and acceleration. The control rebuilds the analysis, halves the step and uses NewtonLineSearch with all 24 iterations. Both policies use Newmark 0.5 and 0.25, UmfPack, Transformation, RCM and at most seven halvings. The deepest subdivision observed was two. The policy constants come from [Direct](m6_direct_trial.py). A separate test exercises its actual `controls()` adapter with a test double and checks that 24 is restored before rebuilding. The native component trial has no Maxwell devices.

The benchmark checks identical attempted times, methods, return codes, common norm prefixes and all recorded accepted values across policies and repetitions. It stops without a success receipt on divergence. Signed shear is checked against the j-end global Z force and slip against j minus i vertical displacement. Work integrates average adjacent shears times signed slip increment over accepted substeps. Vertical balance uses the summed dynamic support reactions minus free-node vertical inertia.

## Observed results

On native OpenSees 3.8.0 all six histories completed in every pair. Peaks are absolute maxima and work is signed.

| Header and motion | Iterations at 24 | Iterations at 8 | Slip, mm | Shear, kN | Work, kJ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 576 triangular | 424 | 376 | 4.59982 | 735.315 | 12.56561 |
| 576 half-cosine | 509 | 413 | 4.60372 | 735.315 | 12.59099 |
| 825 triangular | 389 | 373 | 4.78463 | 370.443 | 6.59042 |
| 825 half-cosine | 406 | 358 | 4.78383 | 370.443 | 6.61113 |
| 586 triangular | 418 | 370 | 4.60530 | 725.616 | 12.41559 |
| 586 half-cosine | 511 | 415 | 4.61030 | 725.616 | 12.44125 |

Both policies accepted 983 steps and rejected 23 per suite. The 22 exhausted primary attempts saved 16 iterations each, reducing the total from 2,657 to 2,305 (13.25%). The remaining rejection was a line search. Successful Newton attempts took up to three iterations. Successful line searches needed up to 14. Each recorded signed history matched exactly. Free translational residuals stayed below 4.575e−10 kN, moment residuals below 2.734e−11 kN·m and vertical imbalance below 4.804e−12 kN.

Across six paired runs, median suite compute time decreased from 1.7323 s to 1.5171 s (12.42%). Median elapsed time decreased from 1.9061 s to 1.6919 s (11.24%). Compute includes native algorithm selection, solves and analysis rebuilds. Elapsed also includes stepping and in-memory response checks. Both exclude loading, initial domain construction, process startup and file writing. Iterations count convergence tests, including failures. Line search can incur extra internal evaluations.

The default controls omit gravity initialization, the surrounding structure, ground motion, global damping and devices. A successful full-domain Newton step requiring more than eight iterations could instead trigger a cutback, change the accepted grid and alter both response and cost. Check such steps, device rollback, accepted clocks and synchronized signed responses in a separate building comparison before applying a runtime estimate.

## XY rejections 32 through 42

This opt-in suite needs only the staged XY directory below `$direct` and the first 42 rows of its `Rejected_Iterations.csv`. Use the same thread settings and a separate unused output folder.

```powershell
python -B -m tools.kobe_recovery.m6_cutback_control $direct $xyOutput --xy-32-42 --repeats 6
$env:M6_CUTBACK_XY_RESULTS = $xyOutput
python -B -m pytest -q tests/test_m6_cutback_control.py
```

Eight of eleven XY rejections had a leading rotation about Y at a node shared by three floor cells beside a header. The program checks the rejection index, node, DOF, solver and attempted duration against the recorded evidence and verifies the storey, middle station, eight cells and three-cell incidence. Rejections 36, 37 and 40 had leading translations and fall outside this suite. The locations select components. Neither the rejected corrections nor the tower's displacements are imposed on the isolated domain.

The two displacement histories above start from **fresh local gravity** for every policy. During ten equal static steps the right jamb stays at zero. Each retained node receives its full staged factored gravity vectors, including any nodal moments. The loads remain constant as the right jamb switches to prescribed motion and the transient clock starts at zero. These local forces can include tributary loads from outside the cut edges. The surrounding floor and wall restraints of the tower are absent. Vertical balance adds signed gravity to the support reaction sum before subtracting inertia. Signed work begins at the equilibrated shear and slip and excludes work during preload.

A third policy, **replay**, uses the first baseline's accepted increments for each specific header and forcing. Integer ticks check complete coverage and correct alignment of each subdivision. Fresh analysis uses the 24-iteration limit, Newton on full 10 ms intervals and NewtonLineSearch on smaller increments. Any rejected replay step or changed recorded history stops the comparison. The policy skips failed attempts and their rebuilds. It requires an existing baseline for the same case and provides no schedule for a new record or an unknown future interval.

The targeted receipt also checks a fingerprint of all nodal displacements, velocities and accelerations after gravity and at every accepted substep. The accepted signatures compare times, algorithms and norm traces. The early policy additionally compares the common rejected norm prefixes. Neither this check nor the support balance certifies unrecorded material history variables.

### Results across both motions per header

| XY rejection | Header | Storey and bay | RY node | Baseline iterations | 8/24 iterations | Replay iterations |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 32 | 699 | 24 W37 | 24839 | 942 | 798 | 702 |
| 33 | 700 | 23 W37 | 24721 | 761 | 697 | 665 |
| 34 | 701 | 22 W37 | 24603 | 943 | 799 | 727 |
| 35 | 575 | 23 W22 | 24744 | 761 | 697 | 665 |
| 38 | 586 | 12 W22 | 23446 | 1016 | 872 | 728 |
| 39 | 581 | 17 W22 | 24036 | 854 | 742 | 686 |
| 41 | 831 | 17 W42 | 24055 | 854 | 742 | 686 |
| 42 | 835 | 13 W42 | 23583 | 948 | 804 | 708 |
| **Total** | | | | **7079** | **6151** | **5567** |

OpenSees 3.8.0 reproduced all 2,623 accepted substeps exactly across three policies and six repetitions per history. This includes the local gravity state, all recorded motion fingerprints, signed hinge shear, slip, tangent, work and residuals. Both adaptive policies rejected 58 full steps and five line searches. Successful Newton steps needed up to three iterations and successful line searches up to 14. The deepest cutback was 1.25 ms. Replay rejected zero steps. The largest free force residual was 4.961e−10 kN or smaller, free moment residual 6.761e−11 kN·m or smaller, and absolute vertical imbalance 8.577e−12 kN or smaller.

| Policy | Iterations saved | Median compute, s | Median stepping loop, s |
| --- | ---: | ---: | ---: |
| Direct 24/24 | 0 | 4.60343 | 5.19835 |
| Early 8/24 | 928 | 4.05645 | 4.64954 |
| Replay 24/24 | 1512 | 3.66839 | 4.25186 |

Relative to Direct, median solver time fell by 11.88% for early cutback and 20.31% for replay. Both reduced compute time in all 48 header and repetition comparisons with the motions summed. Replay used fewer iterations than early cutback for every header. For 575 its paired-motion median compute time was slightly higher at 0.5065 s versus 0.5031 s.

Timing covers the transient comparison only. The totals exclude gravity initialization and the cost of acquiring the first baseline schedule. Compare timings only within the same suite because the targeted run also fingerprints all nodal states. These histories contain no Maxwell links or ground acceleration. Full-building reuse requires independent checks of the source, preload, accepted time sequence, devices and signed responses.


## Thirteen openings with the guarded policy

From the checkout with access to the prepared model, use a new output path outside both orientations.

```powershell
python -B -m tools.kobe_recovery.m6_cutback_control $direct $newOutput --guarded-xy --repeats 6
```

This adds XY openings 577, 578, 828, 829 and 580 to the original eight. Verify the leaders of attempts 65–71 and the local geometry. Apply fresh local gravity, then one triangular and one smooth ±5 mm imposed history per opening. Alternate policy order by repeat. Each comparison checks preload, nominal times, the common norm sequences, reactions, signed response and the digest of the retained nodal kinematics at each accepted step. Preserve all three CSVs and Results.json.

In six pairs on OpenSees 3.8.0 both policies accepted 4,261 steps and rejected 101 per complete set. The 10/24 method reduced the total iterations from 11,438 to 10,164. Median solver time fell from 7.0863 to 6.3402 s. Median elapsed time including in-loop checks fell from 8.0037 to 7.2627 s. Every recorded accepted state matched. The timing excludes local model construction and gravity. For 829, triangular and smooth trials changed from 417 and 464 iterations to 375 and 394. A separate trial starting the next interval with halves changed the sequences. Keep that setting off for a matched comparison. No full-building runtime reduction has yet been measured for either option.

## Reusing the guarded grid

Use `--guarded-reuse` for a separate two-policy comparison on the same thirteen gravity-loaded openings. With this checkout on `PYTHONPATH`, use the single-thread settings above and an unused output folder.

```powershell
$newOutput = Join-Path $direct "Window_245_345/GuardedReuse"
python -B -m tools.kobe_recovery.m6_cutback_control $direct $newOutput --guarded-reuse --repeats 3
$env:M6_GUARDED_REUSE_RESULTS = $newOutput
python -B -m pytest -q tests/test_m6_cutback_control.py
```

For each opening and motion, the first adaptive guarded pass supplies its own accepted grid. Replay follows that grid in a fresh local domain, skipping rejected trials. Both policies allow ten Newton iterations on a full 10 ms step and 24 line-search iterations on a smaller step. Order is adaptive first, replay first, then adaptive first. Each repeat includes all 13 openings and both prescribed ±5 mm paths. The earlier eight-opening replay retains its original 24/24 limits.

| OpenSees 3.8.0, all 26 histories | Adaptive guarded | Guarded replay |
|---|---:|---:|
| Accepted steps per suite | 4,261 | 4,261 |
| Rejected attempts per suite | 101 | 0 |
| Iterations per suite | 10,164 | 9,014 |
| Native compute per repeat, s | 6.4414, 6.4140, 6.4284 | 5.7088, 5.6832, 5.6996 |
| Elapsed stepping loop per repeat, s | 7.3747, 7.3353, 7.3556 | 6.6233, 6.5945, 6.6525 |
| Median native compute, s | 6.4284 | 5.6996 |
| Median elapsed stepping loop, s | 7.3556 | 6.6233 |

Median compute fell 11.34% and median elapsed fell 9.96% (1.111× speedup). Elapsed time fell in 76 of 78 paired cases. For triangular motion alone the elapsed medians were 3.5845 and 3.3024 s. For smooth motion they were 3.7675 and 3.3209 s. Medians of individual subsets need not sum to the median for the complete suite.

All six passes per case matched exactly on the gravity state, accepted time grid, solver methods and accepted norm sequences. Recorded signed shear, slip, tangent, work, vertical balance, residual measures and all nodal kinematic digests matched at every accepted step. Maximum free residuals were 4.961 × 10⁻¹⁰ kN and 6.761 × 10⁻¹¹ kN·m or less. Absolute vertical imbalance stayed below 8.577 × 10⁻¹² kN. The optional receipt test checks the saved hashes, order, limits, recorded rows and accepted attempts, excluding timing and policy identifiers.

Timing excludes assembly, gravity, output writing and acquisition of a prior grid for replay. These are synthetic local histories. They cannot establish savings for an unseen earthquake interval or the tower, which also includes device rollback, wall response and full-domain diagnostics.
