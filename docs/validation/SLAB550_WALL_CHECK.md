# P36 wall audit for the 550 mm beam study

> Historical control for the gross concrete model. Use the [corrected wall evidence](FLOOR_TRANSFER.md) and the [230921 hoop check](20261226_FLOOR550/Hoop_review.md) for the later schedule.

[Source and reproduction](../source/components/nbc105/slab550_wall_check.py.md) · [Audit code](../../components/nbc105/slab550_wall_check.py) · [Floor transfer](SLAB550_PATH.md)

## What the archived runtime used

The M0–M6 export with `assembly.py` digest beginning `2f9df77699b2` and `wall_steel_plates.py` beginning `0da620138438` already deducted displaced concrete from weight once. In 14 separate ULS and SLS assemblies the concrete wall shells still used the full 600 mm stiffness alongside the 36 mm plate. All 225 wall design rows per layout used steel-to-concrete elastic ratios consistent with the gross concrete section. The latest design checked was the model-matched archive `20261226_223525`. Recheck runtime hashes and the analysis and design dates before applying these observations to newer files.

| Layout | Full gravity kN | D + 0.3L before source exclusions kN | Active horizontal mass × 9.81 kN |
|---|---:|---:|---:|
| M0 | 319,746.708 | 286,146.708 | 284,344.390 |
| M1 | 319,927.660 | 286,327.660 | 284,525.342 |
| M2 | 320,079.083 | 286,479.083 | 284,676.765 |
| M3 | 320,253.374 | 286,653.374 | 284,851.055 |
| M4 | 320,404.797 | 286,804.797 | 285,002.479 |
| M5 | 320,760.039 | 287,160.039 | 285,357.721 |
| M6 | 321,062.886 | 287,462.886 | 285,660.567 |

The gravity ledger uses all load locations. The exported mass basis independently omits horizontal contributions at the original restrained tags. The active quantity above comes directly from OpenSees nodal masses and matches the story-weight table within 3.50 × 10⁻¹⁰ kN. The reaction boundary remains the 32-point physical support case.

### Weight

The 3,230 m² plated area contains 116.28 m³ of steel. The concrete unit weight is 24.992618 kN/m³. The steel unit weight is 7.85 × 9.81 = 77.0085 kN/m³. Using the physical envelope and one centred plate, a plated panel weighs `area × [(0.600 − 0.036) × γc + 0.036 × γs]`. Coupling beam source regions carry concrete without plate. Summing the 375 original wall and header objects gives these quantities in every layout.

| Quantity | kN |
|---|---:|
| Full concrete envelope including headers | 52,934.365 |
| Displaced concrete | −2,906.142 |
| Steel | +8,954.548 |
| Recorded wall and header self-weight | **58,982.772** |

A second deduction would reduce the correct ledger by another 2,906.142 kN. The audit compares each original object with the weight ledger, the factored nodal mass with the unfactored source loads and the actual solver mass with the seismic weight. It never changes the model.

### Elastic sections

All 3,400 steel panels after wall-edge subdivision match their own concrete panel at all four nodes. The concrete and steel shell densities are zero because gravity and mass are assigned through nodal vectors. The plate has E = 200 GPa and the M45 concrete model has E = 33.54102 GPa before its model factors. ULS and SLS concrete factors are 0.5 and 0.7 respectively.

For the same concrete Poisson ratio and an embedded centred plate, the reference membrane term is `factor × Ec × (H − tp)`. The reference concrete bending term is proportional to `factor × Ec × (H³ − tp³)`. A homogeneous equivalent shell matching both uses `h_eq = sqrt[(H³ − tp³)/(H − tp)] = 0.618785908 m` with `E_eq = factor × Ec × (H − tp)/h_eq`. This is a stiffness representation only. Physical thickness stays at 600 mm, the concrete area corresponds to 564 mm, and the steel panel remains explicit. A 564 mm homogeneous concrete layer on its own would give the required membrane term but a different bending term.

Compared with the net reference, the archived combined uniaxial sum of E × thickness is 3.624% high at ULS and 4.135% high at SLS. These percentages describe one section stiffness component. They cannot be applied as correction factors to building periods or member forces.

### Design distinction

The saved `plate_share` values represent steel forces divided by corresponding concrete forces under the export's equal-strain approximation. The ULS V and N ratios are 0.660500 and 0.754857 with gross concrete, compared with 0.702660 and 0.803040 for the net membrane. The ratio test does not verify concrete shear area, local confinement, connection capacity, plate buckling or composite action. Review those checks with updated signed member demands. The audit examines elastic builds only and makes no nonlinear acceptance determination.
