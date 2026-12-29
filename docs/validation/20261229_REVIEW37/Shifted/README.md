# Strength comparison for the 1,175 mm offset receivers

**Numerical screens clear. Keep the detailing on hold.** The highest beam ratio rises from 0.917486 in the unshifted comparison to 0.960820 after the routing changes. None of the 756 modified zone-layout rows exceeded the project strength or pitch reference. The sixteen B-cage projections with 17 mm clear space remain below the 25 mm diagnostic target. Transitions, corner steel, bar support and anchorage require a separate detail.

## What moved

The archive supplies 36 column-to-column receivers per layout, each with a 4,700 mm clear span. This study uses the coordinates in Study37/Routing/Routes.csv at all 72 ends. The 1,175 mm depth equals the project L/4 ceiling. The section has five Ø40 bars per face at each end and three Ø20 side rows per side. The middle uses five Ø40 top and thirteen Ø40 bottom bars. Fe550, 45 MPa concrete, nominal 25 mm cover to Ø16 eight-leg links and 75 mm pitch are retained. Shift55 refers to a 55 mm lift of the bottom layer. It does not identify a wall plate.

| Beam ends with raised bottom bars | New top / bottom depth from the top | Original resistance, either sense | Revised hogging / sagging resistance |
|---|---:|---:|---:|
| 259 END, 279 START, 589 END, 559 START | 61 / 1,059 mm | 3,673.14 kN·m | 3,595.60 / 3,489.74 kN·m |
| 1197 END, 1205 END, 1102 START, 1110 START | 126 / 994 mm | 3,370.23 kN·m | 3,304.63 / 3,237.49 kN·m |

The revised side rows and lateral positions also apply to the remaining 64 ends. The four wall receivers 287, 295, 321 and 331 are outside this family. All other members retain the original Trial F sections for the joint calculation.

## Governing checks

| Check | Peak or minimum | Location |
|---|---:|---|
| Equivalent shear and torsion stress / 4 MPa | 0.960820 | M4, 1102 START, 51.8 m |
| Flexure and torsion | 0.684815 | M2, 259 START, ESM ULS |
| Apex mechanism | 0.836991 | M4, 361 MIDDLE |
| Transverse links | 0.503731 | M4, 1102 START |
| Outer legs | 0.074611 | M2, 1110 START |
| Minimum nonroof column / beam capacity | 1.309863 | M2, 1322 X, against 1.2 |

At 1102 START, half the 8,217.71 kN brace imbalance plus gravity gives 4,196.49 kN. This governs over the direct envelope of 521.68 kN and the capacity shear of 2,107.56 kN. Applying the project factor 1.05 gives 4,406.31 kN. The independent torsion envelope is 60.54684 kN·m. At 994 mm effective depth these yield 3.843279 MPa. The 0.960820 result combines independent envelopes and capacity actions. It cannot be assigned to a single earthquake or spectrum ordinate.

Gravity, ESM SLS, ESM ULS, MRSM SLS and MRSM ULS peak flexural ratios are 0.100448, 0.611232, 0.684815, 0.495382 and 0.548708 respectively. SLS values are resistance comparisons only. Maximum column P–M–M and governing column ratios are 0.629034 and 0.937567. The hierarchy check excludes 30 roof axes among 60 touched axes per layout. Full-frame values also appear in Summary.csv.

## Scope and verification

Each layout used its own 49 archived Preview50 action files and 25 signed or adverse groups. All source digests match the Review 35 action index. No analysis, input regeneration or worker control took place. The section calculation uses the full set of end bar depths in each bending sense, including asymmetric side rows. Transverse link and torsion checks use the smaller effective depth where it governs and the actual distance between the outer Ø40 centres. For the eight lifted ends this horizontal distance is only 636 mm. The formula cannot demonstrate a closed torsional load path or adequate corner detailing. A zero joint-link excess in the arithmetic does not waive confinement requirements.

The readback recomputes shear, stress, mechanism and moment ratios for the 756 rows and 420 joint axes. An independent continuous concrete compression block and axial-equilibrium calculation reproduced both bending capacities at all 72 distinct ends within 0.0103% of the project strip integration. No additional building analysis was used. Beam axial force remains zero in the saved actions. The comparison excludes force redistribution, changes in mass or stiffness, independent frame participation, FVD force transfer and nonlinear history acceptance.

From the repository with the original outputs tree, NumPy and psutil, use a fresh destination for the replay. The second command verifies the saved files in the script's own folder and requires the sibling Routing folder.

```
python -B ../outputs/Study37/Shifted/shift.py ../outputs ../outputs/Study37/ShiftedReproduction
python -B ../outputs/Study37/Shifted/verify.py
```
