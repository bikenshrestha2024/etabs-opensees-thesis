# How much shear reaches the central plate?

**At the project's cracked ULS stiffness, a 55 mm plate carries 52.63% of the shear in the isolated elastic panel.** The 36 mm plate carries 41.27%. The larger plate lowers the concrete force by 3,698.40 kN for the same imposed shear. The concrete stress still exceeds the project's effective-length reference in this idealization.

## Reference and scope

The M5 Gorkha XY P36 pier Y12_Z4-8_X6-12@4 reached 32,558.54 kN at 47.4575 s. This test applies that magnitude as an independent static shear in each direction. No 1.3 factor is applied to this partition. The factor in the separate whole-web screen has a different purpose. These results cannot reconstruct missing synchronized P36 peak forces or establish the response of a revised building.

The archived M5 object 625 has eight unequal strips spanning 6 m in Y and 4 m vertically. The model represents M45 concrete and an embedded steel plate in a 600 mm gross wall. With a 55 mm plate each concrete skin is 272.5 mm. The plate replaces 55 mm of concrete exactly once. Geometry, parameter and software file digests are in [Inputs](Tables/Inputs.csv).

| f | Plate | Steel share | Steel kN | RC kN | Steel MPa | Mean RC MPa | RC stress on 0.8L, MPa | RC reference ratio |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.50 | 36 mm | 41.27% | 13,436 | 19,122 | 62.21 | 5.65 | 7.06 | 1.698 |
| 0.50 | 55 mm | 52.63% | 17,135 | 15,424 | 51.92 | 4.72 | 5.90 | 1.418 |
| 0.25 | 55 mm | 68.96% | 22,453 | 10,105 | 68.04 | 3.09 | 3.86 | 0.929 |
| 0.35 | 55 mm | 61.35% | 19,973 | 12,585 | 60.53 | 3.85 | 4.81 | 1.157 |
| 0.70 | 55 mm | 44.24% | 14,405 | 18,153 | 43.65 | 5.55 | 6.94 | 1.668 |
| 1.00 | 55 mm | 35.71% | 11,627 | 20,932 | 35.23 | 6.40 | 8.00 | 1.924 |

The scalar f multiplies the concrete shell modulus. [NBC 105:2025 §3.4 and Table 3-1](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) give cracked-wall **flexural** factors 0.50 and 0.70. Scaling in-plane shear stiffness with the same factors follows the project's elastic shell implementation. The code calls for a rational stiffness assessment. All rows here use one fixed force for comparison, including the 0.70 sensitivity. Avoid applying f to nonlinear materials already simulating cracking.

## Numerical verification

Let G = E/[2(1+ν)]. Use E = 200 GPa and ν = 0.30 for steel, 33.54102 GPa and 0.20 for concrete. For plate thickness t, wall thickness D and width L, define S = Gs t and C = f Gc (D−t). Under compatible pure shear, the steel fraction is S/(S+C), and the top translation is VH/[L(S+C)]. The repository's elastic_share returns S/C, a steel-to-concrete ratio. Convert a ratio r to a fraction using r/(1+r). The check verifies both quantities.

The script uses the project's net_concrete and place_elastic functions with paired [ShellMITC4 elements](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html) and [elastic membrane plate sections](https://openseespydoc.readthedocs.io/en/latest/src/elasticMembranePlateSection.html) on the same nodes. Horizontal force follows top-edge tributary length. Vertical and out-of-plane displacements are fixed, in-plane translation is free above the base and only the rotation normal to the wall remains free. These restraints impose pure shear. Side reactions supply the balancing couple. The setup excludes building flexure, axial loads, inertial redistribution and nonlinear material history.

OpenSees 3.8.0 tested one strip, the eight exported strip widths rounded to micrometre precision, and the same eight split at elevation 6.5 m. The 60 comparisons cover both load signs, five factors and two plates. Maximum relative discrepancy was 1.43 × 10⁻¹⁴ or less for displacement, reaction balance, [element end forces](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html) and all integration-point shear stresses. Shell membrane resultants are divided by physical material thickness. Concrete uses both net skins together. [Results](Tables/Results.csv) and [summary](Tables/Summary.csv) preserve full precision.

## Interpretation

The 0.8L reference compares RC force with 0.8L(D−t) × 0.62√45 using consistent units. It adapts the project RC check based on NBC Annex A §5.2 to net concrete. It is a separate diagnostic from the measured mean shear stress and from any composite capacity decision. With the inherited peak force, P55 needs a plate fraction of 66.58% to reach this reference. Algebra gives f = 0.27878 at equality. [Thresholds](Tables/Threshold.csv) describe sensitivity. Selecting stiffness to force a pass would invalidate the comparison.

Four archived P36 samples above 90% of the total peak show fractions from 52.05% to 52.70%. They are nonlinear samples at different times from the exact peak. Their proximity to the P55 elastic estimate is coincidental. Compare the revised building using synchronized signed component forces on the same cut.

Run from the repository root using the project's Python environment and original sibling outputs. Choose a fresh directory or append --verify to compare an existing table folder. This command creates only the isolated panel.

```
python -B ../outputs/Study40/Panel/panel.py ../outputs/Study40/PanelReadback
```
