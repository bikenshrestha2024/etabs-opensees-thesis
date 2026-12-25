# Wall shear in the nonlinear time history, 25 December 2026

NBC 105:2025 does not name a wall shear stress limit for the nonlinear time history. The 0.62√fck limit is a rule for the factored design shear, and all walls pass it in ESM and MRSM. In the earthquake trials the stress goes over that limit. It stays in the reports as an extra screen, and the supervisor decides how strict the check has to be.

## What the code says

| Source | Rule | Applies to |
|---|---|---|
| NBC 105:2025 Annex A §5.2, printed pp. 76–77 | Shear stress at most 0.62√fck = 4.159 MPa for M45, otherwise redesign the wall section | Factored shear force of the design (ESM and MRSM) |
| NBC 105:2025 §9.3.3.1, printed p. 48 | Storey drift within §5.6 | Nonlinear time history |
| NBC 105:2025 §9.3.3.2, printed p. 48 | Inelastic deformation within the limits of the material standards | Nonlinear time history |
| NBC 105:2025 §9.3, printed p. 45 | The analysis verifies that response stays within the limits assumed in design | Nonlinear time history. A strict reader can include the shear stress here |
| [FEMA 356](https://www.nehrp.gov/pdf/fema356.pdf) (2000) Table 6-19, p. 6-52 | Drift of a shear wall at most 0.60% for life safety and 0.75% for collapse prevention, primary members. Axial load at most 0.15 Ag f'c, otherwise the wall is checked by force | Nonlinear procedures, walls governed by shear |
| [PEER 2017/06](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) §6.8.3, pp. 6-9 to 6-12 | Wall shear is a critical force. 1.3 times the mean peak must stay below the reduced strength | Tall buildings in the United States, at the larger MCE_R shaking |

## Results of the finished trials

Ten trials with the 350 × 20 brace: M1 and M4 with three records, M3 with four. NBC §9.3.3 takes the mean only when there are more than seven records, so these means are provisional.

| Check | Limit | M1 | M3 | M4 |
|---|---:|---:|---:|---:|
| Highest wall shear use in ESM and MRSM | 1.00 | 0.80 | 0.96 | 0.78 |
| Storey walls above 0.62√fck on the mean, of 125 | screen | 22 | 31 | 28 |
| Highest mean stress divided by 0.62√fck | screen | 1.52 | 1.95 | 1.57 |
| Horizontal bars needed / provided, mean | 1.00 | 0.95 | 0.89 | 0.93 |
| Strain of the horizontal bars, mean | 1.00 | 0.78 | 0.77 | 0.81 |
| Strain of the diagonal concrete, mean | 1.00 | 0.82 | 0.77 | 0.80 |
| Highest mean shear angle of a pier | 0.60% | 0.58% | 0.58% | 0.61% |
| Highest mean shear angle of a whole wall | 0.60% | 0.46% | 0.43% | 0.45% |

The shear angle is the recorded shear displacement of an element divided by its height. The value of a pier is the length-weighted mean of the element peaks. FEMA 356 limits the total drift of the wall segment, which also contains bending, so the comparison is approximate. The highest pier is the 2 m pier at X = 16–18 m, Y = 12 m, in storey 3. In M4 it is 1% over the life safety value and below the collapse prevention value. In Northridge alone the same pier reaches 0.73–0.76%. The gravity stress of the 12 m walls at the base is about 0.15 of 36 MPa, which is at the axial limit of the FEMA table.

The stress is highest in the lowest three storeys and, with steel brace outriggers, at storey 13. With dampers at storey 13 (M4) the highest mean there falls from 1.95 to 1.30.

## What can be done

| Option | Effect | Opinion |
|---|---|---|
| Thicker walls | [Earlier study](../20261224_COMMON_480_SIZES.md): base shear of the Y walls 15.0, 18.4 and 23.6 MN at 600, 800 and 1,000 mm. The stress falls only 6–8% because stiffer walls attract more shear | Not useful |
| M60 concrete | Limit 15% higher | Not enough |
| More horizontal bars | The limit is a concrete limit, so the ratio does not change | Bars already pass |
| Close the doors in the lowest storeys | X walls up to one third lower if the shear stays the same. The 6 m Y walls do not change | Partial, changes the plan |
| Dampers at the outrigger storey | Peak at storey 13 falls from 1.95 to 1.30 | Already in M2, M4 and M6 |
| Judge by deformation | Follows §9.3.3.2 | Recommended, supervisor to confirm |

No size is changed because of this screen.
