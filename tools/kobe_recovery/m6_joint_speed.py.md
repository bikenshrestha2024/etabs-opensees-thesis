# Solver timing and reversal checks on the M6 connected slice

**The fitted wall completed the 0.060% local cycle at both 10 and 5 ms. The current Direct wall did not pass the balance check.** The 2.5 ms fitted control needed a fresh run with one known problem increment handled differently. The only measured algorithm speed ratio below comes from matched, balanced 0.020% cycles. Do not project this ratio to M0–M6 earthquake runtimes.

## Reproduce

Use the pinned worker and the same private Direct archive as the [connected trial](m6_joint_trial.py.md). Run from the portable checkout with Python 3.12 and OpenSeesPy 3.8.0. Each command needs a fresh interpreter. No existing solver can share this process because the assembly wipes its local OpenSees domain.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT "Load_Path/Step_Trials/Direct"
python -B -m tools.kobe_recovery.m6_joint_speed $direct --worker-repo $env:KOBE_WORKER_REPO --suite reversal --run-name Reversal1
python -B -m tools.kobe_recovery.m6_joint_speed $direct --worker-repo $env:KOBE_WORKER_REPO --suite speed --run-name Speed1
$env:M6_JOINT_SPEED = Join-Path $direct "Window_245_345/JointSpeed"
$env:M6_JOINT_RESULTS = Join-Path $direct "Window_245_345/JointTrial"
python -B -m pytest -q -p no:cacheprovider tests/test_m6_joint_speed.py tests/test_m6_joint_trial.py
```

The CLI requests one numerical thread. Each command creates a separate, exclusive child folder under `Window_245_345/JointSpeed`. Use a different short alphanumeric name for reruns. The optional tests check the original two receipt names. The CSV includes committed samples only. Report.json includes source and history hashes, all solve times, accepted iteration counts, first failed step and signed work over each available path. A failed attempt costs time but receives no response sample. An incomplete history receives no speed credit.

## Fixed inputs and verification

The [storey 13 builder](m6_joint_trial.py) reconstructs the same 186 elements and 210 nodes on every trial. It includes the frame, 100 wall cells, 50 floor cells, two openings, two braces and two Maxwell links. It preserves the original device stiffness and nonlinear laws within each wall choice. The [fitted wall](m6_wall_trial.py.md) is a separate material hypothesis. Its unconfined and confined plane-stress matrices match specified monotonic peaks and use the V161 bar assignment. Direct keeps the archived hybrid. No tower response is simulated.

The 24 cut supports and 92 driven upper joints are local boundaries. Five gravity increments apply the same local seismic preload as the earlier joint trial. The massless slice has no tower damping. The top X displacement is the specified drift times the storey height times sin³(2πt / 1.6). The upper velocity and acceleration follow the same analytical motion. The common imposed histories include one reversal in each direction. The two amplitudes are 0.76 and 2.28 mm.

The transient tests retain Transformation constraints, RCM, UmfPack and average-acceleration Newmark. The [displacement increment tolerance](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) tightens from 10⁻⁸ in the previous local trial to 10⁻¹¹. The iteration cap rises from 24 to 64. [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) uses the current tangent and a restart dimension of three unless stated otherwise. The cap allows occasional expensive increments. A rejection ends the run immediately. Failed domains never supply committed data to a subsequent trial.

The post-commit screen checks every free reaction and the X and Z cut balance plus the independently summed vertical actions at nodes 1304, 1308, 1312, 16824 and 17031. Force limits are 10⁻⁴ kN and free moment limits are 10⁻³ kN m. These are numerical comparison limits. The test does not reconstruct the full moment resultant, Y support reaction balance or tower inertia. Signed lateral work uses the negative summed base X reaction and measured top displacement. Each spring or device work uses its own ordered force and deformation. Trapezoidal integration includes recoverable energy. The comparison checks common signed stations and computes work with every increment on each grid.

## Speed at 0.020% drift

Each cell below uses the same fitted wall and a 10 ms grid. Three runs per algorithm alternate order in pairs. Repetitions had identical full recorded responses within each method. Timing includes the 160 transient increments and excludes setup and gravity.

| Algorithm | Iterations | Median analyze time, s | Median with sampling, s | Maximum free force, kN |
|---|---:|---:|---:|---:|
| Newton | 755 | 11.100 | 11.523 | 2.6 × 10⁻⁷ |
| Krylov–Newton | 950 | 7.763 | 8.189 | 2.3 × 10⁻⁷ |

Krylov reduced native solve time by **30.1%** and sampled stepping time by **28.9%**. Both peaked at 6,886.146 kN cut shear with 2.23738 kN m signed cut work. Maximum absolute differences at the same stations were 3.08 × 10⁻⁷ kN across force channels and 1.93 × 10⁻¹¹ mm across deformation channels. The largest change in any signed work integral was below 7.87 × 10⁻¹² kN m. Solver time varies with hardware and machine load.

## Higher reversal at 0.060%

| Wall and grid | Last committed s | Largest accepted iteration count | Free force kN | Z imbalance kN | Peak shear kN | Signed cut work kN m |
|---|---:|---:|---:|---:|---:|---:|
| Fitted 10 ms | 1.600 | 56 | 1.78 × 10⁻⁷ | 2.39 × 10⁻⁷ | 9,625.75 | 15.205 |
| Fitted 5 ms | 1.600 | 26 | 1.32 × 10⁻⁶ | 3.70 × 10⁻⁷ | 9,626.40 | 15.250 |
| Fitted 2.5 ms | 0.2575 | 11 | 1.20 × 10⁻⁷ | 1.18 × 10⁻⁷ | incomplete | incomplete |
| Fitted 2.5 ms replay | 1.600 | 39 | 7.32 × 10⁻⁷ | 3.04 × 10⁻⁷ | 9,627.38 | 15.299 |
| Direct 10 ms | 1.600 | 52 | 42.88 | 105.19 | 10,856.81 | 16.662 |
| Direct 5 ms | 0.805 | 32 | 80.33 | 93.88 | incomplete | incomplete |

Only one accepted increment needed more than 24 iterations in each complete fitted run. Original grids needed 56 at 1.040 s and 26 at 0.260 s respectively. The first 2.5 ms run exhausted the 64-iteration budget at increment 104, ending at a target of 0.260 s. A new run from gravity used dimension four on increment 104 only and returned to three on the next increment. That targeted replay depends on the observed rejection. Its single changed step cannot support an automatic prediction for another grid or earthquake.

Using the 10 ms grid as reference, maximum signed differences at common stations in the refined replay were 0.514% of peak shear, 0.766% of peak opening slip and 0.0771% of peak link force. The cut work increased 0.618%. Peak shear agreement alone understates the time-history differences. The largest Direct free residual again occurred at node 18544 in UZ. Tightening the increment norm did not eliminate it. The [panel trace](m6_joint_trial.py.md) describes the separate evidence for a crack-family transition. Achieving this local target does not resolve the original physical-model uncertainty.

## Implications for the full histories

The pinned [Direct policy](m6_direct_trial.py) uses 10 ms Newton, 10⁻⁷ tolerance and 24 iterations before adaptive halving and line search. The retained accepted and rejected CSV records to 3.45 s show maximum successful 10 ms counts of six in both orientations. Smaller accepted steps reached 24. At an unchanged failure sequence, a cap of seven only on full steps would remove 17 iterations on each of 81 XY and 66 YX failed full steps. That is 1,377 of 5,924 XY and 1,122 of 4,775 YX reported iterations. These are conditional iteration counts. Real runtimes include line searches, reassembly, recording and differences after rollback.

A separate full-step cap trial is a conservative first check for the existing physics. Preserve the full smaller-step allowance. Compare accepted clocks, rejected-step rollback, signed histories, energy, forces and wall residuals. A reduction in iteration count alone cannot demonstrate equivalent response. [Reduced elastic modal screens](m6_screen.py.md) retain nonlinear devices while omitting important structural nonlinearities. They cannot substitute for full nonlinear histories. The connected-cut results support testing Krylov separately with a verified wall law. They give no evidence for loosening the displacement tolerance, changing the real device stiffness or skipping balance checks.
