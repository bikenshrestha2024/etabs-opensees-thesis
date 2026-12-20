# Replaying the M45 joint cut after failed increments

The 0.100% drift cycle now reaches 1.60 s on all three grids. The 2.5 ms history needs one extra accepted sample at 0.23625 s. The two 0.300% drift trials remain incomplete and cannot supply a peak response for the full cycle. This is a prescribed storey 13 cut with artificial boundaries, no tower mass and no earthquake input. The procedure leaves all material, element, device, support and solver tolerance inputs unchanged.

## What changed

Use the [M45 cube-grade reference](m6_joint_equilibrium.py.md) generated with `--dual --cube --extended`. The conversion to 36 MPa is a research assumption. The original files retain the early stops. A new output directory keeps this follow-up separate. The driver checks the reference model and history digests, active web card, native version and test controls.

The optional search tries [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) at restart dimension 3, [Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html), [Newton line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) with its defaults and then bisection, and Krylov–Newton at dimension 2. When all fail it halves the step and tries both halves in order, starting with Newton and moving dimension 3 to last. It stops after six halvings or if the next rejection exceeds the 90-attempt search budget. These choices are numerical experiments. A search resets the analysis objects after each rejection, then discards the entire domain.

Only the schedule carries forward. A separate domain starts at gravity with the same [Newmark method](https://openseespydoc.readthedocs.io/en/latest/src/newmark.html), gamma 0.5 and beta 0.25. Each prescribed motion uses the original [Path time series](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/timeseries/pathTimeSeries.html). A new midpoint follows its piecewise-linear interpolation. Each accepted increment must pass the two [NormDispAndUnbalance](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispAndUnbalance.html) limits of 1e-8 and 1e-5 within 64 iterations. Both norms are mixed numerical quantities. The driver then reassembles free equations, wall jamb forces and six cut resultants independently. Rejection within the proposed accepted schedule aborts the replay. A terminal failed probe on an incomplete case is recorded outside the committed history.

## Measured local response

At 0.100% drift, the fresh replay used 1.25 ms of Newton followed by 1.25 ms of Krylov–Newton with dimension 2 over 0.235–0.2375 s. The two substeps took six and 45 iterations respectively. All other steps kept 2.5 ms and dimension 3. Through the original 0.235 s stop the reported shear, slips and device forces reproduced exactly. The new history contains 642 rows including gravity.

| Local quantity | First half ends at 0.23625 s | Second half ends at 0.23750 s |
|---|---:|---:|
| Imposed X (mm) | 1.947606 | 1.969096 |
| Opening 462 slip (mm) | 2.088421 | 2.088099 |
| Opening 462 shear (kN) | 713.523 | 668.502 |
| Opening 710 slip (mm) | 2.084609 | 2.084302 |
| Opening 710 shear (kN) | 713.523 | 670.504 |

Both springs unloaded as their slips decreased slightly while the imposed displacement increased. This is a local reversal in the model. It provides no evidence of physical damage or calibrated shear capacity. The cut reaction reached 13,952.79 kN. Peak residual components over the committed history were 9.63e-6 kN and 5.89e-6 kN m on free equations and 8.29e-9 kN at the four jambs.

Each entry below is the maximum absolute difference of signed values on common stations divided by the peak magnitude of the corresponding reference channel, in percent. The extra midpoint stays in the recorded history and has no reference value.

| Reference interval | Matched stations | Cut shear | Slip 462 | Slip 710 | Device 105009 force | Device 105010 force |
|---|---:|---:|---:|---:|---:|---:|
| 10 ms | 161 | 0.6343 | 0.4393 | 0.0941 | 0.0895 | 0.0497 |
| 5 ms | 321 | 0.6234 | 0.4352 | 0.0898 | 0.0431 | 0.0098 |

The finer history differs from both coarser results more than they differ from each other. That leaves local time-step sensitivity open.

### Remaining 0.300% stops

| Parent interval | Last accepted s | Failed target s | Imposed X at last commit (mm) | Largest retained translation | Largest retained rotation |
|---|---:|---:|---:|---|---|
| 10 ms | 0.230937500 | 0.231093750 | 5.56957 | 3971 UZ | 3971 RX |
| 2.5 ms | 0.231015625 | 0.2310546875 | 5.57343 | 3971 UZ | 3971 RX |

Both histories remain balanced through their last accepted times. The two spring shears there are 713.52 kN, with slips of 6.72–6.73 mm. The last rejected correction points to the boundary intersection of walls 13 and 496 at (6, 12, 46.367) m. A correction cannot demonstrate physical failure. Check the corner panel constitutive response, confinement, discretization and cut restraint sensitivity before extrapolating to the whole building. Neither the tower nor the original motion histories were changed.

## Reproduce

Run from the analysis checkout using the same private inputs and interpreter as the reference. Choose new empty output paths. The first invocation uses the observed schedule. The second repeats the full search before replay. A successful command can include documented incomplete cycles. Read both `complete` and `balanced` in `Report.json`.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT 'Load_Path/Step_Trials/Direct'
$study = Join-Path (Split-Path $env:M6_OPENING_ROOT) 'Joint_Review'
$ref = Join-Path $study 'CutCubeExtended'
$env:M6_RECOVERY = Join-Path $study 'CutRecovery'
python -B -m tools.kobe_recovery.m6_joint_recovery $direct --worker-repo $env:KOBE_WORKER_REPO --reference $ref --out $env:M6_RECOVERY
python -B -m pytest tests/test_m6_joint_recovery.py -q -p no:cacheprovider
$env:M6_RECOVERY = Join-Path $study 'CutDiscovery'
python -B -m tools.kobe_recovery.m6_joint_recovery $direct --worker-repo $env:KOBE_WORKER_REPO --reference $ref --out $env:M6_RECOVERY --discover
python -B -m pytest tests/test_m6_joint_recovery.py -q -p no:cacheprovider
```
