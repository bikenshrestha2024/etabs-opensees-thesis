# Inertia sensitivity of the M6 storey 13 cut

The [original prescribed cut](m6_joint_recovery.py.md) isolates the joint response without nodal masses. It retains the rate-dependent links and static gravity preload. A [tangent probe](m6_joint_tangent.py.md) found an abrupt change at the shared wall corner near 0.231 s. Translational inertia is one mechanism that can change the transient tangent there. This sensitivity asks whether the same drift history can be followed when the archived nodal masses are restored.

## Physical assumptions

The M6 source model stores a distributed mass at each of 208 original nodes in the cut. The two coincident coupling spring nodes 25038 and 25039 carry zero added mass. The assignment follows the worker's `components/model/assembly.py` lines 2141–2147 under `SOURCE_DISTRIBUTED`. The sum is 334.453214 kN s²/m per translational direction, including the restrained boundaries. Node 3971 carries 1.171927 kN s²/m. The code checks all six mass components at every node. It leaves all rotational mass components zero. It adds no Rayleigh damping, stiffness, penalty springs, artificial mass or element density.

Retaining the node masses is a sensitivity assumption. The original distribution can include tributary contributions from members truncated by the cut. The local model lacks the surrounding tower and diaphragm constraints. The fixed lower boundary and prescribed upper displacement, velocity and acceleration impose a 1.6 s reversed sine-cubed motion in X, with nominal peak drift 0.300% over 3.8 m. The separate [M45 cube assumption](m6_cube_wall.py.md) gives a 36 MPa cylinder target. No claims about the tower, Kobe orientation or measured joint capacity follow from this test.

## Numerical safeguards

The [OpenSeesPy mass command, §4.9](https://openseespydoc.readthedocs.io/en/latest/src/mass.html) assigns degrees of freedom directly. The [dynamic reactions, §7.7](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html) include inertial effects. For an independent equilibrium check, the driver subtracts mass times [nodal acceleration, §6.12](https://openseespydoc.readthedocs.io/en/latest/src/nodeAccel.html) from gravity and applies the [cut equations](m6_joint_equilibrium.py.md), including force lever arms and geometric corrections. Only constrained components of the reactions are used as external loads. The numerical limits are 1e-4 kN for each force balance and 1e-3 kN m for each moment balance.

The solver uses [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) with restart dimension 3, [average-acceleration Newmark](https://openseespydoc.readthedocs.io/en/latest/src/newmark.html) and the same [dual norm test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispAndUnbalance.html) as the original cut. The increment norm is limited to 1e-8 and the mixed right-hand side to 1e-5. Both limits must pass within 64 iterations during replay.

1. Search a separate domain for a schedule, allowing up to six halvings. A search tries 24 iterations before subdividing and 64 at the finest step. It stops at 500 rejections per input grid. The JSON schedule includes unverified proposals.
2. Discard the search domain. Start from gravity and replay the proposed schedule with no intervening rejected steps. Stop on the first failure. The CSV records only accepted states. This separation matters because a repeat of accepted steps can differ from a search that encountered rejected steps.
3. The optional `--resume` reads only the verified CSV prefix after checking its digest, solver controls, model digest, grade and balance flag. It rebuilds the entire domain, repeats those steps from gravity, then extends on a fixed grid. The first increment aligns with that grid and every original input station is preserved. All prior numeric values must reproduce exactly. No OpenSees state is restored from disk.

## Observed limits

| Test | Motion sampling (ms) | Last independently balanced station (s) | Next event |
|---|---:|---:|---|
| Newmark search replay | 10 | 0.8850000 | Rejected 0.625 ms trial |
| Newmark search replay | 2.5 | 0.8312500 | 55.6331 kN imbalance at 0.8325000 s |
| Newmark extension at 0.3125 ms | 10 | 1.1384375 | Rejected 0.3125 ms trial |
| Newmark extension at 0.3125 ms | 2.5 | 0.8315625 | 93.8249 kN imbalance at 0.8318750 s |
| TRBDF2 from gravity at 1.25 ms | 10 | 0.3075000 | Rejected 1.25 ms trial |
| TRBDF2 from gravity at 1.25 ms | 2.5 | 0.3537500 | Rejected 1.25 ms trial |
| TRBDF2 from gravity at 0.625 ms | 2.5 | 0.3856250 | Rejected 0.625 ms trial |

The separate 10 ms motion with 0.625 ms TRBDF2 increments was stopped by request. Its last console update showed 0.936875 s. No final replay history or balance verdict is available for that interrupted case. The partial MassTRBDF625 folder contains only one case in Report.json and cannot support a two-grid comparison.

The 10 ms search stopped at the 500th rejection at 1.275 s. The 2.5 ms search reached 1.6 s with 388 rejections. Neither result survived independent replay to its search endpoint. The original 2.5 ms diagnostic continued past its first post-commit imbalance to 1.025 s before the next solver rejection. It showed a maximum unbalanced component of 16,412.7 kN on the excluded portion. The original files are retained for auditing. The current driver stops at the first independent failure, places that state in `replay_failure.failed_state` and excludes it from the CSV and peak response. `balanced` is false whenever this occurs. The extension excluded all prior 2.5 ms rows from 0.8325 s onward. The extension's new failure at 0.831875 s also invalidates that row.

The [force reassembly probe](m6_joint_reform.py.md) localizes the discrepancy to a wall layer at an unchanged displacement. The largest absolute translational residual on the 10 ms Newmark extension was 9.20e-6 kN. A successful prefix cannot establish full-cycle convergence. There is no complete matched-time response comparison from these tests.

The [OpenSeesPy TRBDF2 method, §5.6.2.5](https://openseespydoc.readthedocs.io/en/latest/src/trbdf2.html) alternates trapezoidal and three-point backward steps. `--trbdf2-ms` specifies the actual OpenSees step and always starts a separate domain from gravity. This changes the numerical dissipation and requires its own step sensitivity check. It leaves the physical material model and independent equilibrium limits unchanged.

## Reproduce

Set the private input paths and worker environment as in the [recovery guide](m6_joint_recovery.py.md). Use new output folders. Read both `balanced` and `complete` in each Report.json. A successful diagnostic process can still document a rejected step.

```powershell
$prior = Join-Path $study 'MassRecovery'
$env:M6_INERTIA = Join-Path $study 'MassFinish'
python -B -m tools.kobe_recovery.m6_joint_inertia --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out $prior
python -B -m tools.kobe_recovery.m6_joint_inertia --direct $direct --worker-repo $env:KOBE_WORKER_REPO --resume $prior --tail-ms 0.3125 --out $env:M6_INERTIA
$trial = Join-Path $study 'MassTRBDF2'
python -B -m tools.kobe_recovery.m6_joint_inertia --direct $direct --worker-repo $env:KOBE_WORKER_REPO --trbdf2-ms 1.25 --out $trial
$env:M6_INERTIA = $trial
$env:M6_TANGENT = Join-Path $study 'CornerTangent'
python -B -m pytest -q -p no:cacheprovider tests/test_m6_joint_diagnostics.py
```

## Diagnostic negative controls

On the original solver, repeat the fresh two-grid command with a new output and either `--damage-only web` or `--damage-only all`. These isolate the effect of removing the incremental plastic branch, with a monotonic refit. For the 36 MPa unconfined cylinder target the web fit uses β = 0, Aₙ = 2 and the same E, ν and tensile input. For the all-card control, each boundary also sets β = 0 and Aₙ = 1. In that case the normalized strength function is y² exp[Bₙ(1−y)] where y² is normalized strain. Its maximum at y = 2/Bₙ gives Bₙ = 2 − ln(E εpeak / fpeak) and the threshold E εpeak (Bₙ/2)². Use consistent stress units. This changes unloading response and has no experimental calibration here. See the [constitutive reference](wall_source.py.md).

In the 0.30% reversal the web-only version reached 1.60 s at the 10 ms grid after 266 rejected search attempts. On the 2.5 ms grid the replay reached 0.84625 s and the next state at 0.8475 s missed equilibrium by 134.414 kN at node 3952. With all cards changed, the two fresh replays rejected a step after 0.75 and 1.05 s respectively. These experiments failed the paired check. No tower model uses either variant. Search attempts precede a clean replay and do not count as committed states. A complete and balanced history is required on both grids before reporting a sensitivity comparison.

## Repeat with the separate research solver

The [trial-state correction](wall_source.py.md) allowed both motion grids to pass 0.8325 s in this cut. Solver rejections still occurred. The first clean replays reached 1.19 and 0.9125 s for the 10 and 2.5 ms prescribed histories respectively. The searches used to select these increments had 241 and 300 rejected attempts. Starting from gravity with uniform 0.625 ms Newmark increments instead led to rejection after 0.369375 and 0.3675 s. A smaller uniform step alone did not complete the cycle.

Using the balanced prefixes and extending with 0.3125 ms steps completed the 10 ms case. The 2.5 ms case rejected the increment starting at 1.1171875 s. Splitting just that increment in half and replaying the complete history from gravity completed the second case. These two final schedules had 1,608 and 2,677 accepted steps. All six force and moment balances passed at every committed station. The respective peak nodal errors were 9.901e−6 and 9.170e−6 kN, and 5.705e−6 and 5.482e−6 kN·m.

Use the [isolated runtime](wall_runtime.py.md) with the same case files and fresh output directories. The `--refine-plan` option checks the source schedule and accepted history, bisects only a rejected step with code −3 after a balanced prefix, and restarts from gravity. It allows five clean attempts and a minimum step of 1/128 of the motion interval. An equilibrium failure is ineligible for this operation. `--scan-plan` accepts only complete balanced Newmark histories on the same research build. It requires byte-identical response CSVs after replay. Omit `--scan-case` for a single process covering both histories.

```powershell
$common = @('m6_joint_inertia','--direct',$direct,'--worker-repo',$env:KOBE_WORKER_REPO)
python @runtime @common --newmark-ms 0.625 --out Uniform625
python @runtime @common --out PatchedMass
python @runtime @common --resume PatchedMass --tail-ms 0.3125 --out PatchedSmaller
python @runtime @common --refine-plan PatchedSmaller --out SelectiveTail
python @runtime @common --scan-plan SelectiveTail --scan-case stress10 --out ReversalScan10
python @runtime @common --scan-plan SelectiveTail --scan-case stress2p5 --out ReversalScan25
$env:M6_REVERSAL_SCAN = (Get-Location).Path
python -B -m pytest -q -p no:cacheprovider tests/test_m6_joint_diagnostics.py -k scanned_cut
```

The [wall scan](wall_scan.py.md) captures all 2,800 integration-point/layer vectors across 100 panels meeting 132 distinct wall nodes. It runs before the first coupling force query and again after dynamic reaction assembly and independent cut checks. The [coupling scan](coupling_scan.py.md) includes 20 nodes and 18 elements at openings 462 and 710. Its signed actions, spring deformations and end equilibrium checks appear in `Coupling_Scan.csv` beside `Wall_Scan.csv` under each case. If a scan fails, inspect those files at the failing station. A missing report or incomplete case cannot qualify an analysis.

Both scans finished, each including the gravity endpoint. Across 4,287 states the wall comparisons showed zero changes in 12,003,600 paired layer vectors. Neither coupling assembly showed a force, moment or deformation change during reassembly. All 114 columns in both response files reproduced the earlier histories byte for byte. With concurrent work, the scanned replays took 160.29 and 287.37 seconds, of which the paired wall snapshots and comparisons used 35.12 and 57.39 seconds. These timings include no adaptive search. They measure a local high-drift test only.

## Why the two complete replays still require review

The cut shear maxima across all accepted states were 24,869.52 and 24,736.53 kN. At the 161 common 10 ms motion stations, the largest simultaneous shear discrepancy was 13.14% of the peak magnitude on the coarser grid. The same comparison gave slip discrepancies of 11.37% and 10.93% at openings 462 and 710, and force discrepancies of 5.55% and 1.62% for links 105009 and 105010. The opening shear histories were especially sensitive to reversal.

| Opening | Time, s | 10 ms slip, mm | 2.5 ms slip, mm | 10 ms shear, kN | 2.5 ms shear, kN |
|---|---:|---:|---:|---:|---:|
| 462 | 0.40 | 14.006 | 14.262 | +713.52 | −2.29 |
| 710 | 0.39 | 14.222 | 13.926 | −18.28 | +713.52 |

The motion sampling and the integration schedules both differ above. A separate check held each sampled motion fixed, reproduced all 114 response columns through 0.35 s, and then compared 0.15625 and 0.078125 ms steps through 0.42 s. Across the 509 and 602 common stations respectively, the maximum signed shear differences normalized by the corresponding coarser-step peak magnitude were 17.02% and 90.16% at opening 462, and 29.93% and 29.38% at opening 710. The corresponding cut shear differences were 1.26% and 1.67%. For example, at 0.35078125 s on the 2.5 ms input, opening 462 had 13.32813 versus 13.33185 mm slip but −0.31 versus +643.02 kN shear.

Both [candidate spring backbones](../../components/sections/coupling_beam_hinge.py) reach 713.52 kN at only 0.005093 mm. Their initial tangent is approximately 140,094 kN/mm. The factor of 200 times the elastic beam stiffness is a numerical idealization. The [builder](../../components/model/lintel_beam_hinge.py) uses [Hysteretic](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html) with zero unloading degradation exponent. The very steep branch warrants a separate stiffness and unloading sensitivity test with the combined beam stiffness controlled. These differences between histories are distinct from a force changing at a single unchanged state. No hinge strength, stiffness, reinforcement or solver tolerance was changed by the scanner. This prescribed local reversal cannot establish whole-building time-step accuracy, material calibration or seismic acceptance.

The [opening 462 study](opening_reversal.py.md) accounts for the 643.33 kN difference using lower-node vertical inertia. See the [Kobe comparison](reversal_review.py.md) for the limits of the revised trial.
