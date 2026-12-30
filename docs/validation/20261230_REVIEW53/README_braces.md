# M5 brace diameter and receiver sensitivity

## What changes if the wall stays at 21 mm?

A 482.6 × 21 mm CHS is a candidate for a separate numerical trial. At the saved axial demands its design comparisons are 0.93731 in tension and 0.96532 in compression. The 406.4 × 21 mm B21 values are 1.12263 and 1.19693. The larger section also raises the expected downward pull from about 6,024 to 7,216 kN with 30% residual compression. With the existing B21 receiver cages, **all 56 receivers exceed the mechanism comparison**. The larger tube alone does not resolve the issue.

The table shows the 482.6 × 21 mm candidate with 1,100 × 1,150 mm receivers and the R32 bars described below. The short spans reach their quarter-span depth limit for a 1,400 mm column.

| Square column | Shortest clear span | Peak at 30% | Peak at 0% | Residual at unity | Downward force at unity |
|---|---|---:|---:|---:|---:|
| 1,300 mm | 4.70 m | 0.93901 | 1.31788 | 25.171% | 7,713.28 kN |
| 1,400 mm | 4.60 m | 0.94735 | 1.32980 | 25.870% | 7,641.19 kN |

The controlling check is shear with torsion at storey 13, beam 303, middle zone. A 457 × 22 mm CHS with 1,050 × 1,150 mm R32 receivers gives respective thresholds of 27.839% and 28.513%. These are calculated thresholds for a fixed demand comparison. The 30% value is a sensitivity ceiling. The calculation supplies no evidence that a brace retains this much compression in the building.

## Recorded evidence

- `BraceSources53.csv` contains one tension and one compression peak in each of 41 completed braced intervals. There are 34 older P36 windows, M1 and M3 common T1, M5 original T1, three M5 L5R40 windows and M5 B21. Runs without braces and interrupted records are excluded. P36 and B21 use direct kN values. T1 and L5 use the recorded design ratios times their original curve b strengths. The largest tension of 8,952.52 kN occurred at B21 leg 1233 and the largest compression of 8,568.34 kN at B21 leg 1236. These independent maxima are used only for individual axial comparisons.
- `BracePairs53.csv` checks 56 simultaneous pairs in each of the three M5 Gorkha XY runs. For the 3.8 m rise and 3 m half bay, downward force is the sum of signed leg forces times rise over length. Horizontal force at the same instant is the absolute difference times half bay over length. The downward peaks are 2,652.79 kN in original T1, 2,573.35 kN in L5R40 and 2,650.61 kN in B21, all at storey 13 receiver 287. At 47.375 s the B21 forces were −3,189.72 and +6,566.80 kN, giving 6,045.57 kN horizontally. That instant does not establish the horizontal maximum. Each historical run has its own sections and bars. No matched common T1 Gorkha result is assumed.
- `BraceOptions53.csv` checks 27 diameters and wall combinations as analytical sections. Eleven meet the fixed-force strength and geometric comparisons. The project uses 345 MPa steel, E = 200 GPa, K = 1, 4.84149 m pin length, a design factor of 1.10 and curve b with imperfection factor 0.34. The inverted V slenderness comparison uses the project NBC 105:2025 Annex B helper. The conditional highly ductile round tube limit uses 0.053E/(1.25 Fy) = 24.57971 without rounding. The 508 × 18 mm option has D/t = 28.22. These are analytical comparisons, independent of shortening and extension response checks.
- `ReceiverOptions53.csv` gives 966 alternatives across 168 receiver zones per case. Both common and B21 cages are checked on the existing 950 × 1,150 mm receivers for every tube. B21 uses 75 mm pitch in 74 zones and retains the remaining 100 mm pitches. These two calculations repeat the Review 52 mechanism summaries to within rounding. The additional bar and width grid covers the eleven tubes that met all brace comparisons.
- `ReceiverZones53.csv` preserves 2,016 zone results for 457 × 22 with 1,050 mm R32 and 1,300 mm R36, plus 482.6 × 21 with 1,100 mm R32. Each has 1,300 and 1,400 mm column cases and 0% and 30% compression cases. In `ReceiverResidual53.csv`, interpolation uses only the R32 cases with the same controlling stress branch at both endpoints. The script checks all 168 zones again at unity and 0.0001 percentage points either side.

## Receiver assumptions and limits

The apex comparison uses the project implementation of ANSI/AISC 341-22 §F2.3(b) and ANSI/AISC 360-22 §E3. For tensile strength T and expected compression C, vertical demand is (T − rC) × 3.8 / 4.84149 and horizontal demand is (T + rC) × 3 / 4.84149. The horizontal component is reported separately. Assigning it all to one receiver or to zero axial load in a revised structure would require evidence on the actual load path. The receiver diagnostics use the saved M5 elastic beam actions, which have zero recorded axial force in this set.

R32 uses 12Ø32 on both faces at the ends and on the top at midspan, with 18Ø32 on the bottom at midspan. R36 uses 14Ø32 and 18Ø36 in the same positions. Both use six Ø16 hoop legs at 75 mm spacing. The section routine includes side bars and checks layer fit and minimum and maximum face areas. It uses M45, Fe550 and the project's hoop stress cap. The displayed layer count follows the available width. The original support moment, gravity and elastic shear comparisons are retained, with increased capacity shear where the revised end strengths require it. For wider or deeper beams a separate factored gravity increment uses 1.5 × 25 kN/m³ times added area. Torsion comes from the saved envelope. No gravity reduction is credited for a shorter span.

The project enforces beam depth at most one quarter of the clear span under NBC 105:2025 Annex A §4.1.1(c). The 36 two-column spans shorten from 4.70 to 4.60 m when columns grow from 1,300 to 1,400 mm. Twenty other spans have a 3 m arm with no deduction on that side. The dual-depth sensitivity uses 1,175 or 1,150 mm on short spans and 1,300 mm on longer spans. The existing project section table also requires width ≤ depth. Rows outside this additional constraint are retained as separate arithmetic sensitivities. For example, a 1,300 mm wide R36 receiver at 1,400 mm columns with the 457 × 22 brace reaches 0.99738 at zero residual, but its short-span width exceeds depth. **No option in the screened project shape grid clears the zero-residual case and all the brace comparisons together.**

The screens do not include updated frame stiffness, column or joint interaction, all adjacent member forces, nonlinear redistribution or cyclic deterioration. The preferred diameter for any further test depends on which residual bound is justified. No revision has been installed or solved.

## Reproduction

From the repository root, use the frozen outputs tree and an unused destination.

```text
python -B docs/validation/20261230_REVIEW53/braces53.py ../outputs NEW_DIRECTORY
```

The reader checks hashes against Reviews 45, 50 and 52, T1_INTERACTION, the common M5 design and the receiver register. It uses the existing section routines in `components/nbc105` and the archived `screen_sizes.py` and `brace_sensitivity.py`. It starts no solver or queue.
