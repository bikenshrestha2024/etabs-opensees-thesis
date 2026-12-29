# Nonlinear shear sharing in M5 wall 625

**Increasing the plate from 36 to 55 mm raises its share of the nodal shear at equal load. The reinforced concrete still exceeds the project reference in all four P55 comparisons.** The panel shows why an assumed percentage cannot close the building check.

## What was held constant

The saved M5 Gorkha XY P36 whole-pier shear envelope at Y12_Z4-8_X6-12@4 is 32,558.54 kN at 47.4575 s. Each static path below crosses this magnitude. We interpolate between adjacent steps on the first crossing in each direction. The negative branch uses negative shear. The table gives magnitudes, while [the underlying table](Tables/Matched.csv) retains signs. There is no multiplier on the applied shear and no claim that a revised building develops the same force.

| Plate | Top Z | Path | Movement, mm | Plate nodal kN | Plate share | RC kN | RC / reference |
|---:|---|---|---:|---:|---:|---:|---:|
| 36 mm | Fixed | First | 3.095 | 13,604 | 41.78% | 18,955 | 1.683 |
| 55 mm | Fixed | First | 2.446 | 16,429 | 50.46% | 16,130 | 1.482 |
| 55 mm | Fixed | Reverse | 2.452 | 16,464 | 50.57% | 16,094 | 1.479 |
| 55 mm | Fixed | Reload | 2.649 | 17,788 | 54.63% | 14,770 | 1.358 |
| 36 mm | Free | First | 3.836 | 16,788 | 51.56% | 15,771 | 1.401 |
| 55 mm | Free | First | 2.768 | 18,467 | 56.72% | 14,091 | 1.295 |

The reference adapts the project's RC wall check from [NBC 105:2025, Annex A §5.2](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) to the two concrete skins. Using 0.8 × 6,000 mm × 545 mm × 0.62√45 MPa gives 10,880.17 kN. At the selected force this requires 66.58% of shear outside the RC component. This is a diagnostic for RC demand. A composite wall requires a separate acceptance basis. No RC capacity has been added to the steel web strength.

## Physical and numerical assumptions

The script reads numeric arguments from the archived direct model without executing it. It verifies hashes, target geometry and reinforcement against the [source manifest](Tables/Sources.csv). The isolated 6 m by 4 m panel contains 18 nodes and eight unequal wall segments. Each has one [E-SFI-MVLEM-3D](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html) with five FSAM strips using the original ConcreteCM and SteelMPF materials, sharing corner nodes with one [ASDShellQ4](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html) using the project's three-layer [J2 plate](https://openseespydoc.readthedocs.io/en/latest/src/J2Plasticity.html). Perfect compatibility is imposed at the nodes. Slip and separation are excluded.

The 600 mm gross model uses 564 or 545 mm of net RC. At 55 mm, bar ratios scale by 564/545 to preserve bar area and the project's out-of-plane thickness modifier changes from 0.670165 to 0.693400. The material curves retain the P36 calibration to isolate the thickness effect. Plate E is 200 GPa, ν is 0.3 and model yield stress is 345 MPa. The plate uses no hardening. RC response is nonlinear. Average plate membrane shear stress reaches only 47.04 MPa on the P55 first restrained crossing.

The base is fixed. All top nodes receive the same Y displacement. Their rotations and out-of-plane displacements are fixed. Fixing their vertical movement produces a shear test under restraint, with about 10,963 kN of compressive top reaction at the P55 first crossing. Releasing their individual vertical movements allows dilation. Neither case replicates the actual building boundary forces. There is no gravity preload, adjoining wall, coupling beam or seismic inertia in this experiment. The imposed restrained path is 0 → +4 → −4 → +4 mm. The free vertical comparison uses only 0 → +4 mm. All paths start from zero material history.

The shear partition sums signed global Y nodal resisting forces separately for the two element families at the same cut. The plate membrane estimate sums segment width times average local Nxy at four integration points. For P55 with fixed top Z at the first crossing these are 16,429 kN nodal and 15,525 kN membrane. ASDShellQ4 includes drilling stabilization. Its nodal forces and section stresses are different outputs. The difference belongs to the shell response and cannot be counted again as concrete shear.

## Verification and limits

OpenSees 3.8.0, Newton, UmfPack and NormUnbalance 10⁻⁶ with a 50-iteration limit were used without fallback. Repeating at 0.04 and 0.02 mm increments changes the reported fractions by at most 0.011 percentage points. Every accepted step balances the two Y force sums against the opposing edge reactions within 4 × 10⁻¹⁰ kN. One step per free-Z path has a post-commit vertical residual of about 1.18 kN. Both steps bracketing every crossing remain below 0.0001 kN in that check. Exploratory free-Z reversals showed much larger post-commit residuals, up to 326 kN, and were excluded. [Path samples](Tables/Path.csv) retain responses every 0.2 mm on the finer paths.

The saved P36 history had four samples above 90% of the old peak, with plate shares of 52.05–52.70%. The isolated first free-Z result is close but does not recover the missing peak share. This study provides no building-level pass or failure for a revised section.

To reproduce from the project root with the original saved M5 inputs, use a fresh destination or append --verify to compare an existing table directory. Only the extracted panel is built.

```
python -B ../outputs/Study40/Native/native.py ../outputs/Study40/NativeCheck
```
