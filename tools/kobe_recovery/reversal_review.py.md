# Reading the opening 462 review

Open **Live stress checks → Opening 462** or use the shared [stress review](stress_review.py.md) from either Studio results project. The viewer is read only. A stopped solve keeps its last recorded time. The GUI shows live local progress independently of the last published comparison.

## Study matrix

[Runner and isolated runtime](opening_reversal.py.md) · [Source and control register](opening_462_sources.md) · [Kobe motion mapping](kobe_joint_motion.py.md)

- Under Reversal, Base starts refinement at 0.35 s. Average00, Damped00, Average90 and Damped90 start at 0.30 s. Their suffixes coarse and mid mean 0.15625 and 0.078125 ms, respectively. Damped90 also has fine at 0.0390625 ms and optionally half at 0.01953125 ms.
- Under KobeReversal, each folder name ends in the axis assignment and the number of maximum steps per 10 ms source interval. Original, DampingOnly and Series90 use both XY and YX at 10 and 5 ms. Series90 adds 2.5 and 1.25 ms, then 0.625 and 0.3125 ms as paired evidence becomes available. Smooth90 is a separate 2.5 and 1.25 ms interpolation experiment. OriginalReplay and Series90Replay repeat accepted schedules for complete 10 and 5 ms trials.
- Original uses the 200× tangent and average acceleration. DampingOnly changes the Newmark parameters. Series90 also assigns 90% of elastic shear flexibility to the spring. Smooth90 uses the same model with quintic interpolation. The legacy Original receipts predate Experiment.json. Their control identity depends on the original study record.

From One_Metre run `python -m tools.kobe_recovery.reversal_review Joint_Review/Consistency` then `python -m tools.kobe_recovery.stress_review Joint_Review/Consistency`. Both commands use existing local results. The publisher checks the required receipts, history digests, station times, runtime identity, matched motion metadata, reported balance and scan coverage before replacing the page. Scan repeatability for this experiment uses the existing [wall limit](wall_scan.py.md) of 10⁻⁷ kPa with unchanged strains and zero coupling changes. The older core report retains its exact-zero checks. The [tests](../../tests/test_opening_reversal.py) optionally read private data via M6_OPENING_PROOF.

## Interpretation

Measure maximum absolute differences of signed forces at common times. Keep native subdivisions for peak magnitudes and signed trapezoidal spring work. Work in kN·mm divided by 1000 gives kJ and includes recoverable storage. A plateau can hide a timing error. The finest paired plots show the 120 ms around the largest common-time force difference for each orientation.

Prescribed drift peaks through 3.60 s were 0.3709% XY and 0.3161% YX. These are inputs from the elastic M6 screen with nonlinear devices. The original XY trial at 10 ms stopped at 3.49 s with 601 retries. At 5 ms the original XY and YX completed in 314 and 281 s with 522 and 487 retries. Series90 completed in 136 and 131 s with 91 and 73 retries. The processes ran concurrently under varying load. These times characterize the local experiments only.

The three completed original schedules all stopped early on independent replay. The four 10 and 5 ms Series90 replays reached the target without retries. Raw hashes differed, with maximum 462 force change under 0.000001 kN. This is a different test from step refinement. On the original YX grids the maximum 462 difference was 865.74 kN. The Series90 differences between 10 and 5 ms were 229.59 kN XY and 258.63 kN YX. Between 2.5 and 1.25 ms the differences were 279.59 and 222.13 kN. Smooth90 gave 306.54 and 269.98 kN. Matching the original data knots does not remove sensitivity to interpolation or earlier material history.

## Higher-drift decision

Both Series90 orientations completed from gravity without a single retry at 0.625 and 0.3125 ms. This removes rejected attempts as an explanation for the difference in this pair. Each orientation has 5,761 common stations including preload. The smaller increment costs roughly 1.8 times as much in these concurrent runs.

| Assignment | Elapsed s at 0.625 / 0.3125 ms | Max Δ462 kN | At s | Max Δ710 kN | Right end Δ462 kN | FVD 105009 ΔkN | Spring work kJ at 0.625 / 0.3125 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| XY | 352.8 / 633.9 | 496.35 | 2.276250 | 392.58 | 468.10 | 159.52 | 7.828 / 7.630 |
| YX | 353.1 / 644.9 | 361.29 | 3.209375 | 237.13 | 358.97 | 31.63 | 8.685 / 8.296 |

The time shown is for Δ462 only. Each other maximum can occur at another time. The largest Δ462 is 69.56% XY and 50.63% YX of the finer-grid absolute peak. All four spring peaks equal 713.523 kN. The trial therefore fails to establish time-step independence. The same-state checks on these four runs stayed within the existing limits. Smaller steps with fixed Newmark parameters also change the numerical damping of high frequencies. No unique physical failure mechanism can be inferred from these histories.

The worst differences above occur below 0.30% imposed vector drift. Restricting the same pair to common times at or above the separate harmonic amplitude of 0.30% gives 504 XY and 151 YX stations. The maximum differences at 462 remain 179.80 kN XY and 137.62 kN YX, with root mean square differences of 76.76 and 58.70 kN. At 710 the corresponding maxima are 298.77 and 136.94 kN. This slice tests sensitivity during larger imposed drift. It supplies no performance limit.

An interrupted first attempt at these four refinements and the finest harmonic test left partial scans without final receipts. Those scans remain separate. Each reported rerun started from a new gravity state. The complete record lasts 40.94 s. These local comparisons cannot qualify the full [M0–M6 analyses](layout_native.py.md). Review the actual diagonal detailing, unloading and force transfer against tests, then verify step, mesh and solver sensitivity at high drift in both tower orientations before a full comparison. No full-tower ETA follows from the local experiment.
