# Confined concrete, wall mesh and coupling diagonals of the final sizes

[Report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/README.md) · [Final sizes](../20261230_FINAL_SIZES/README.md) · [Codex's M50 comparison](../20261230_REVIEW56/README.md)

On 30 December 2026 the user pointed out that the grade is the unconfined strength while the nonlinear model uses confined concrete, set M50 as the highest grade and Ø40 as the largest bar, and asked for wall bars as a mesh in two curtains. No nonlinear run was started for this step.

## Columns with confined strength

`confined_columns.py` reads the saved forces of all 450 columns in nine finished windows. At every saved step it compares both moments with the bending strength at the axial force of that step. The strength comes from OpenSees fibre sections of the four installed cages.

| Concrete | Highest use | Column ends over |
| --- | --- | --- |
| Design strength, unconfined and with safety factors | 1.298 | 32 |
| Unconfined, no factors, M45 | 0.858 | 0 |
| **Confined, M45, as in the nonlinear model** | **0.753** | **0** |
| Confined, M50 | 0.743 | 0 |

- The confined core has 56 to 63 MPa in the columns, 51 to 61 MPa in the wall ends and 39 to 60 MPa in the beams, for a plain strength of 36 MPa (Mander et al. 1988).
- ACI 318-25 §A.7.2.2(c), p. 624, judges the moment of well tied columns by deformation. The strain check of the runs stays, use 0.15.
- The axial force reaches 0.79 of 0.80 P0, ACI 318-25 §22.4.2, p. 440. The limit of IS 13920 §7.1, 0.40 fck Ag, is passed up to 1.6 times. It is a side reference for design forces.
- The columns stay 1,300 × 1,300 mm in M45.
- These nine windows belong to earlier buildings. With `T3` as third argument the script reads the finished runs of the final sizes: highest use 0.73 with confined concrete in the real bending direction (`bend_both`), 0 of 6,300 column ends over. The sum of both moments gives up to 1.006, in one column end of M1 ([review](../20261231_NONLINEAR_STRENGTH/README.md)).

## M50

M50 is allowed, but the final sizes do not need it. It raises the base shear by 2.7 %, the bending strength of the beams above the braces by 0.1 % and the wall shear stress limit by 5.4 %. No building was solved with M50, so these are section and spectrum values.

## Wall mesh

`common_wall_bars.py` replaces 20 different bar sets with two. Each pier has two curtains with vertical and horizontal bars.

| Storeys | Vertical, each face | Horizontal, each face | Wall ends, each 400 mm | Plate |
| --- | --- | --- | --- | --- |
| 1 to 5 | Ø25 at 150 mm | Ø20 at 100 mm | 6 Ø36 | 55 mm |
| 6 to 25 | Ø20 at 150 mm | Ø20 at 125 mm | 6 Ø25 | 36 mm |

- The highest wall use falls from 0.998 to 0.897 in the linear checks of M0 to M6, and bending alone from 0.998 to 0.718.
- Ø40 at the wall ends would bring the steel beside a door to 6.5 % of the concrete beside the plate. The limit is 6 %, NBC 105:2025 Annex A §5.3(4), p. 78. Ø36 gives 5.8 %.
- More bars do not raise the shear stress that the code allows for concrete. The recorded 1.47 of Review 55 is the concrete alone. The steel plate alone carries the whole shear of a pier, use 0.75.
- The wall bars of the finished runs stayed below yield, strain 0.0020 of 0.00275. Stronger walls can still take more shear: [a test on M1](../20261225_WALL_SHEAR_NLTHA/README.md#more-vertical-bars-raise-the-shear) with more wall bars gave up to 11 % more in one storey. With 11 % more, the most used pier would go from 0.75 to 0.84. A new run has to confirm it.

## Diagonals of the coupling beams

The former Ø36 diagonals were anchored with 54 bar diameters, the value for Fe500. Fe550 needs 59.4 (Annex A Table 4.3, p. 74, times 1.5 of §5.5(3), p. 79, times 550/500). Most of them did not end inside the 2 m pier.

| Storeys | Before | Now | Bars need beside the door (mm) | Strength before / now (kN) |
| --- | --- | --- | --- | --- |
| 1 to 10 | 10 Ø36 | 14 Ø32 | 1,860 | 4,437 / 4,511 |
| 11 to 17 | 8 Ø36 | 10 Ø32 | 1,797 | 3,485 / 3,584 |
| 18 to 24 | 6 Ø36 | 6 Ø36 | 1,959 | 2,834 / 2,834 |
| 25 | 10 Ø36 | 12 Ø32 | 1,945 | 1,625 / 1,628 |

The strength stays within 3 %, so the finished runs still speak for these beams. Their highest use is 0.943 in the linear checks. In the runs their rotation reaches 0.21 of its limit.

## Steps

1. `confined_columns.py <outputs> <new result folder>` writes the column tables and `Grades.csv`.
2. `common_wall_bars.py <bar tables of the final sizes> <new table folder>` writes the bar tables. [Before](Before/WallAndHeader.json) holds the earlier wall bars.
3. `../20261230_OUTRIGGER_BEAMS/check_trials.py` with the new tables checks every member of M0 to M6.
4. `../20261230_FINAL_SIZES/final_sizes.py` writes the report.

Tests: [test_confined_strength.py](../../../tests/test_confined_strength.py)

The bars that a door cuts, named here as a remark, stand in the tables and in the model since 2 January 2027. See [paired bars](../20270102_PAIR_BARS/README.md).
