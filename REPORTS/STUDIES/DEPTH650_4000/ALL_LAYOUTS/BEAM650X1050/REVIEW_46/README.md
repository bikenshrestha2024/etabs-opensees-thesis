# M5 beam and brace comparison

**Trial B is the next comparison to carry forward.** The table uses the same gravity, ESM and MRSM action sets for the receivers and the same completed L5 Kocaeli XY brace forces. An entry below one describes that particular check. New earthquake response in A and B remains unverified.

| Trial | Brace in mm | Storey 13 beam | Storey 25 beam | Braces above reference | Receivers over |
| --- | --- | ---: | ---: | ---: | ---: |
| Assigned | 406.4 × 20 | 1.02548 | 0.92186 | 18 | 4 |
| A | 406.4 × 20 | 0.89267 | 0.85123 | 18 | 0 |
| B | 508 × 18 | 0.98734 | 0.97031 | 0 | 0 |
| C, sensitivity only | 406.4 × 25 | 1.06642 | 1.04829 | 0 | 48 |

Both new assemblies widen the 28 receivers at each of the two levels. Their 56 resulting sections comprise four 1,375 × 1,168, 36 at 1,375 × 1,175 and 16 at 1,400 × 1,250 mm. They retain longitudinal coordinates and 1,300 mm columns. The widths exceed the column by 75 or 100 mm. Four beams without a brace retain their sizes and reach exactly 1.000 on pitch. See MemberPair.csv for all 60 spans and LegPair.csv for all 112 braces.

Kocaeli XY supplies the brace envelopes and the member and wall histories. Recalculate gravity and the spectrum checks for each new model before interpreting changes in load path. Increasing CHS expected tension increases the apex load. The 406.4 × 25 proposal overloads all 56 receivers if only four beams change, and 48 after all are widened. Leg counts are distinct across tension and compression. Nominal yielding and design comparisons are separate from deformation limits.

## Other members

- M5 has no devices. P36 force and terminal travel comparisons cover 520 device histories. Preserve Cd 5,200 and α 0.4 at both M6 elevations.
- Seven original columns exceed the sampled interaction comparison. Simultaneous end moments are available for 376 of 3,161 states. A lower-column alternative also requires changes to 154 cages.
- The 600 mm composite wall uses a central plate at 55 mm on storeys 1–5 and 36 mm above. Perfect bond and common in-plane motion are assumed. The resulting shear share varies with the cut and time. Eleven plate interaction flags and 34 net concrete stress flags remain. Increasing steel alone can reduce net concrete area and increase the latter.
- Eighty-three coupling beams exceed the sampled diagonal comparison. The peak rotation ratio is 0.25218. A different coupling beam needs a new hinge law and opening check.
- The separate wall, coupling beam and column sensitivities are excluded from A and B. No combined member or construction approval is inferred.

## How to inspect the data

Open the workbook or the **Sizing trials** view in Plate comparison. The review uses the 7.5 s Kocaeli XY diagnostic from Review 45, including 3,161 accepted states. The ongoing L5 study has 133 short windows. ComparisonPlan.csv matches all 19 M5 intervals and both orientations to each new assignment for later evaluation. The plan creates no queue entries.

The two IFC files are coordination geometry. Their model assignments, scripts and check data are in [Review 46 evidence](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261230_REVIEW46).

## Gravity and 96-mode results

| Model | Applied kN | T1 s | Cumulative X % | Cumulative Y % |
| --- | ---: | ---: | ---: | ---: |
| L5R40 | 359232.32543 | 2.22575 | 94.24110 | 93.35172 |
| A | 360756.52539 | 2.23235 | 94.26981 | 93.36535 |
| B | 360899.71351 | 2.22313 | 94.24438 | 93.37853 |

Both new assemblies equilibrated on 32 physical supports. Spectrum and new nonlinear demand are separate. Each of the 3,750 RC segment assignments was checked in both staged engines. Both retain all 450 columns and the same bar positions.
