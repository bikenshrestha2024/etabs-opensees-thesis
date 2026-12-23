# Two errors in the OpenSees wall concrete

24 December 2026. Research evidence for the [wall-concrete correction](../../source/components/nonlinear_time_history/concretecm_correction.py.md) used by the nonlinear building runs. It is not design approval.

## Why this was needed

The M0 run (Kobe, XY, ULS) stopped at 5.975 s. The first iteration of the step was normal. The second moved two joints beside a wall by 10²⁰ m or more, and halving the step made it worse. This is what the wall concrete `ConcreteCM` can cause after a small strain reversal, as shown below.

Two separate programming errors were found in `ConcreteCM.cpp` (OpenSees 3.8.0, commit 04ed155c). The guide describes both. The second one causes the very large stresses.

## Checks

**Corrected library against corrected source.** The source was changed, compiled on its own and driven through the same random strain histories as the library. Building wall concretes and one synthetic concrete were used, 2,500 histories each and 6 million steps in total.

| Pair | Histories that differ | Largest stress gap / strength | Depend on left-over memory |
|---|---|---|---|
| Original library, original source | 153 of 10,000 | 0.28 | 142 |
| **Corrected library, corrected source** | 0 of 10,000 | 7 × 10⁻¹⁶ | 0 |

**Strength.** Two wall concretes of the building, 3,000 histories each:

| Concrete, strength | Largest stress, original | Largest stress, corrected | Histories unchanged to the last digit |
|---|---|---|---|
| 36.0 MPa | 7.0 × 10¹³ kPa | 36,000 kPa | 2,595 (86%) |
| 50.5 MPa | 5.7 × 10¹³ kPa | 50,506 kPa | 2,471 (82%) |

**Around single states.** At 1.0 to 1.3 million accepted states per material, small strain changes of both signs were tried. The original library gave impossible values around 37 to 47 states per material. The corrected one gave none. Between one and four states still have a very steep tangent, because two points of the published rules lie almost on top of each other. Their stresses are normal.

Repeat the source comparison with [this script](../../../tools/kobe_recovery/concretecm_candidate/compare_source_build.py.md).

## Effect on the building runs

Kobe, XY, ULS, the same models, steel and settings, 0.005 s step, tolerance 10⁻⁵ m. The correction is the only change to the solver code. **No run has reached the end of the 40.94 s record yet.**

| Layout | Original concrete: rejected attempts | Corrected concrete | Time to reach 5 s, original / corrected |
|---|---|---|---|
| M0 | 108, stopped at 5.975 s | 0 through 6.0 s | 1.6 |
| M1 | 198 by 5.825 s | 0 through 6.0 s | 1.7 |
| M2 | 171 by 5.975 s | 0 through 6.0 s | 2.0 |
| M3 | 236 by 5.105 s | 0 through 6.0 s | 3.3 |
| M4 | 177 by 5.935 s | 0 through 6.0 s | 1.6 |
| M6 | 170 by 6.120 s | 0 through 6.1 s | 1.5 |

M5 had not started. Peak drift, base shear and floor acceleration changed by 0.2% or less up to about 6 s. At single moments the change reached 1.4% in drift, 2.3% in base shear and 17% in floor acceleration. The energy balance closes within 0.02%.

## What stays

When cracked concrete reverses while its crack is opening (Rule 8 or 88 to Rule 4), the stress still jumps, usually by about 50 kPa and never by more than 490 kPa in these histories. This follows from the published rules and was left alone. Such a jump can still cost iterations.

Results of nonlinear wall runs made before this date used the original concrete. They are kept as history and are not compared with the new runs.
