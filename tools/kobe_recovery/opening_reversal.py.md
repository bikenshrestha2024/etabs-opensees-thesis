# M6 · Resolving the opening 462 force discrepancy

## Evidence

In the 210-node storey 13 [joint cut](m6_joint_inertia.py.md), the prescribed harmonic drift amplitude is 0.30%. The research build holds wall stress on reassembly. Keep the driving motion sampled at 2.5 ms. Starting from gravity, replay the same durations up to 0.35 s and then compare two fixed integration grids.

For the lower assembly at 462 the recorded sign convention gives Vspring = Fz,right + Wz − m az. The mass at 16822 is about 0.573225 t. Wz is −5.62334 kN. At 0.35078125 s the two solutions give

| Step ms | Lower az m/s² | Right Fz kN | Spring shear kN |
|---:|---:|---:|---:|
| 0.15625 | +557.864 | 325.094 | −0.311 |
| 0.078125 | −595.985 | 307.009 | +643.019 |

Changing the integration grid changed the inertia term by +661.415 kN and the right-end shear by −18.084 kN. Their sum explains the +643.331 kN difference between the two spring readings. The comparison involves two distinct trajectories. The observed sensitivity does not establish a failed joint, a broken force path, a validated acceleration or a unique physical cause. The observer checks this balance at both 462 and 710 at each recorded step to 0.0001 kN.

## What reduced the discrepancy

[Stiffness derivation and source limits](opening_462_sources.md) · [Series calculation](shear_partition.py.md) · [Independent tests](../../tests/test_opening_reversal.py)

Refining from 0.30 s instead of 0.35 s avoids changing the grid immediately before the rapid reversal. Every pair below uses the same imposed samples from rest. Compare signed forces at all common times during 0.35–0.42 s. The first two columns are controls. None are calibration factors taken from experiments.

| Refine from s | η | Newmark γ | Steps ms | Max Δ462 kN | Max Δ710 kN | Max Δright 462 kN |
|---:|---:|---:|---|---:|---:|---:|
| 0.35 | 0 | 0.50 | 0.15625 / 0.078125 | 643.33 | 209.66 | 141.96 |
| 0.30 | 0 | 0.50 | 0.15625 / 0.078125 | 117.28 | 127.03 | 77.72 |
| 0.30 | 0 | 0.55 | 0.15625 / 0.078125 | 40.18 | 32.39 | 21.28 |
| 0.30 | 0.90 | 0.50 | 0.15625 / 0.078125 | 82.52 | 81.95 | 97.60 |
| 0.30 | 0.90 | 0.55 | 0.15625 / 0.078125 | 21.39 | 25.64 | 21.51 |
| 0.30 | 0.90 | 0.55 | 0.078125 / 0.0390625 | 12.65 | 16.79 | 13.64 |
| 0.30 | 0.90 | 0.55 | 0.0390625 / 0.01953125 | 8.60 | 8.03 | 7.62 |

The finest nested pair includes 1,793 common stations. The study aligns the clocks at quarter-nanosecond resolution because the smallest increment is 19,531.25 ns. Rounding each clock independently to integer nanoseconds could omit alternating stations on this grid.

At the original comparison time the combined trial reaches the same 713.523 kN plateau on both grids. Check the maxima over the entire interval. Earlier refinement alone accounts for much of the improvement. The redistribution alone can increase right-end sensitivity. [OpenSeesPy Newmark notes 3–4](https://openseespydoc.readthedocs.io/en/latest/src/newmark.html) explain the cost of γ = 0.55, β = 0.275625. It adds numerical damping and loses second-order accuracy. Retain γ = 0.50, β = 0.25 as reference. The 90% fraction and damping are coupled numerical sensitivities only. The redistribution-only pair has joint balance checks but no separate wall scan. Earlier fixed-schedule tests with TRBDF2 stopped near 0.27 s and a late-switch damped test stopped at 0.3125 s. Their partial histories cannot support a ranking.

## Reproduce in a private study

Start from the verified runtime array and direct source documented in [the isolated worker instructions](wall_runtime.py.md). Run from One_Metre. Use a fresh output directory for each test. Example PowerShell commands for the combined trial follow.

```powershell
$study = @('opening_reversal','--direct',$direct,'--worker-repo',$env:KOBE_WORKER_REPO)
$series = @('--fraction','0.9','--method','damped')
$base = 'Joint_Review/Consistency'
python @runtime @study @series --out "$base/Reversal/Damped90_mid" corner --start 0.30 --step-ms 0.078125 --scan
python @runtime @study @series --out "$base/KobeReversal/Series90/XY_2" kobe XY 2 --through 3.60
python @runtime @study @series --out "$base/KobeReversal/Series90Replay/XY_2" kobe XY 2 --through 3.60 --replay "$base/KobeReversal/Series90/XY_2"
```

The corner prefix comes from SelectiveTail. Its parent completion flag covers a longer history. A corner window ends at 0.42 s with no failure and verified balance. The [Kobe driver](kobe_joint_motion.py.md) uses screened, imposed storey motions in both directions, with a different physical scope. [Review the paired histories and limitations](reversal_review.py.md) before considering any tower study.

When available, the separate [damping observer](damped_cut.py.md) includes the summed Rayleigh action at the two split nodes of each centre assembly in its vertical equilibrium equation. The original undamped control still uses zero.
