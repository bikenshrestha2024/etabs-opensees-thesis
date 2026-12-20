# First-storey hinge replay and W42 reversal

From the project checkout, use the selected OpenSeesPy environment and run `python -m tools.kobe_recovery.m6_hinge_replay <M6_Edge_Kobe> <fresh-review-folder>`. This reads immutable prefixes ending at each progress receipt. The script verifies model and demand digests, orientation, component counts, hinge tags and committed times before applying the signed slip sequences to separate [Hysteretic materials](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html). It never advances an existing building worker.

The replay from the first recorded dynamic sample covered original XY through 2.8015625 s, original YX through 3.08 s and shared XY through 2.56 s. All 1,878 recorded shear values at openings 474 and 722 agreed with the material replays in OpenSeesPy 3.8.0. Later prefixes can have more samples. This verifies the response given the recorded slip. It does not validate demand, preload, reinforcement or the rest of the building. Signed work starts at the first recorded dynamic sample and excludes the preceding gravity path. The reversal flag uses nonzero changes in slip without a magnitude filter.

## What changed at W42

In the shared-joint XY history, opening 722 had a signed slip of −0.227599 mm at 2.54 s. The shear plateau was −2,333.958 kN. Rejected attempt 282 had its largest rotational correction at slab node 22167. The vertical corrections at the two ends of spring 9000300 differed by −0.198432 mm. This rejected correction was never accepted as displacement.

Two 5 ms building increments with [Newton line search](https://openseespydoc.readthedocs.io/en/latest/src/newtonLineSearch.html) then reached 2.545 and 2.55 s at displacement norms 1.56e−9 and 1.88e−9. Shear unloaded to −2,300.376 and −2,264.686 kN. The tangent at the plateau in the local control was zero. After the first half step it was 140,093,984 kN/m.

## Local experiment

Combine the actual shear material with one elastic spring in series. Prescribe the recorded slip plus recorded shear divided by the beam stiffness 700,469.920 kN/m. Use [Newton with the initial tangent on the first iteration](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) up to the state at 2.54 s. In six new domains, test three methods on either the direct 10 ms change or the two recorded 5 ms changes. Static load factors use the history timestamps as path coordinates. The local test omits inertia, viscous forces, gravity, axial restraint, adjoining walls and slab.

Ordinary Newton exhausted 48 iterations at both resolutions. The expected OpenSees −3 messages from those controls appear on stderr. Line search converged in three iterations for the direct change. The alternate tangent took two. Both recovered the recorded states within 2.3e−13 kN. The discrepancy between the flat loading tangent and the steep unloading branch can explain a local reversal failure. The prescribed series input contains the measured force. It cannot independently predict the force or explain a later failure in another wall.

`W42.json` keeps the rejected correction apart from accepted slips and forces. `W42.png` draws the accepted paths, and `Hinges.csv` contains each signed comparison. The targeted W42 test requires the original shared XY case identity and attempt 282.

## Optimized Direct trials

Run in an isolated process from the full checkout once both histories exist. Supply the private M6_Edge_Kobe folder and a fresh report directory outside Direct.

```powershell
python -B -m tools.kobe_recovery.m6_hinge_replay $env:M6_OPENING_ROOT $env:M6_REPLAY_REPORT --direct
```

The direct reader requires shared joints, matching orientation and the configured [trial profile](m6_direct_trial.py.md). It replays accepted slip at 474 and 722 in both orientations. It does not run the reference-specific attempt 282 experiment or alter an existing domain. See the [retry study](m6_retry_study.md).

### Isolate the optimized opening 722 reversal

Use `--direct-unload` instead of `--direct` for this experiment. Set the output directory to `Load_Path/Step_Trials/Direct_W42` under the study root to expose its plot and control results on the [live history](m6_response_watch.py.md). Use a new folder for each experiment. The command requires the XY 2.54 to 2.55 s failed Newton attempt, its signed corrections on the two ends of 722, the matching accepted plateau and the two 5 ms recovery steps. The reference and optimized histories have different attempt numbers.

Rebuild the local state through 2.54 s using the tighter 10⁻⁸ displacement test. Every accepted step must match recorded shear within 10⁻⁶ kN and slip within 10⁻¹⁰ m. The two spring forces must also agree within 10⁻⁶ kN. These are replay consistency limits. At reversal only, switch to the recorded trial test (10⁻⁷, 24 iterations here). In the output, `iterations` is the raw OpenSees test counter and can be one larger than the cap on rejection. The two warnings from ordinary Newton are expected for this record. Inspect the rejected target and the logged equilibrium and slip differences before comparing methods.

## Storey 13 opening 462 under a prescribed reversal

The [local cut](m6_joint_inertia.py.md) produced two slip histories for the same 2.5 ms prescribed motion. Both have the same verified history through 0.35 s. From there to 0.42 s the integration steps are 0.15625 ms and 0.078125 ms. This separate replay uses each accepted slip in order from the gravity endpoint, including the intermediate steps unique to the finer grid. The material tester needs only the order of these displacements. The output retains each original clock time. No building worker, wall element, damper or joint feedback participates in the replay.

From the private case directory use the pinned worker and the study folder containing `SelectiveTail`, `Corner156` and `Corner78`. The tool checks the parent model and history digests, identical prefix, cut balance, time grids and original shear reproduction. It writes signed histories to `Forces.csv` and source hashes, force differences and sample counts to `Replay.json`.

```powershell
python -B -m tools.kobe_recovery.m6_hinge_replay $env:M6_OPENING_ROOT $fresh --corner462 $env:M6_REVERSAL_SCAN --worker-repo $env:KOBE_WORKER_REPO
```

The [spring builder](../../components/sections/coupling_beam_hinge.py) sets initial stiffness to 200 times the beam stiffness of 700,469.92 kN/m. The factors 100 and 50 are diagnostic halvings selected for this sensitivity. The replay changes elastic slip at yield and shifts both subsequent points by the same increment so the plastic slip offsets, strengths and [Hysteretic unloading parameters](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html) stay fixed. At the original factor, the installed OpenSeesPy 3.8.0 spring reproduced all 602 and 1,050 observed forces within 2.44×10⁻¹⁰ kN.

| Stiffness factor | Yield slip, mm | Shear on 0.15625 ms history, kN | Shear on 0.078125 ms history, kN | Largest absolute difference, kN |
|---:|---:|---:|---:|---:|
| 200 | 0.005093 | −0.311 | +643.019 | 643.331 |
| 100 | 0.010186 | −0.039 | +676.577 | 676.616 |
| 50 | 0.020373 | +331.294 | +695.050 | 363.756 |

All three differences peaked at 0.35078125 s across 602 common stations. Halving the factor once increased the mismatch. Halving it again reduced the mismatch but still left 364 kN. This sensitivity holds the two observed displacement paths fixed. Changing the actual spring stiffness would also change the solved paths and the composite stiffness of the beam and hinge. The sweep cannot select a production value or demonstrate faster convergence.
