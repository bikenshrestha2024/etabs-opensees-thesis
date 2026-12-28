# Where the 550/P36 floor loads go

> Historical control for the gross concrete model. Use the [corrected wall evidence](FLOOR_TRANSFER.md) and the [230921 hoop check](20261226_FLOOR550/Hoop_review.md) for the later schedule.

[Runner](../../components/nbc105/slab550_path.py) · [Reproduction instructions](../source/components/nbc105/slab550_path.py.md) · [Unit tests](../../tests/test_slab550_path.py)

## First receiving nodes

M1 sends 74.25% of the floor load to ordinary beam spans. A further 0.64% enters beam and CHS junctions. The 84.80% value in the saved gravity report is reproducible with a different force cut. Both calculations below use the same signed component solutions.

The 25 floors carry a combined 125,987.598 kN in each layout. This includes physical slab self-weight of 41,987.598 kN, floor finishes of 18,000 kN, partitions of 18,000 kN and live load of 48,000 kN. The calculation isolates these loads from wall line loads and the weight of other members. It uses the actual 550 mm beam, CHS 406.4 × 20 and 36 mm plated wall domains, including the 32 physical supports, DKGQ floors, explicit coupling beams and the saved ULS elastic modifiers. Static FVD host members are omitted according to each layout's sizing review.

At each slab node add the positive downward applied load to the **upward-positive slab resisting force**. Interior node sums vanish to numerical tolerance. Assign the remaining signed transfer once by location. Wall nodes include wall-end joints shared with coupling beams. Coupling nodes are the remaining coupling top-edge connections. Beam and CHS junctions have a separate column. These percentages show where the load enters the supporting members. They cannot determine the individual share of each element that meets at a joint.

| Layout | Beam span % | Beam and CHS % | Column joint % | Wall joint % | Coupling % |
|---|---:|---:|---:|---:|---:|
| M0 | 74.874 | 0.000 | 2.778 | 17.754 | 4.594 |
| M1 | 74.247 | 0.641 | 2.776 | 17.741 | 4.595 |
| M2 | 74.874 | 0.000 | 2.778 | 17.754 | 4.594 |
| M3 | 73.718 | 1.177 | 2.772 | 17.740 | 4.594 |
| M4 | 74.343 | 0.537 | 2.775 | 17.751 | 4.593 |
| M5 | 72.565 | 2.345 | 2.769 | 17.727 | 4.594 |
| M6 | 73.815 | 1.070 | 2.773 | 17.750 | 4.593 |

## Why the saved report says 84.80% for M1

Take a cut at the column, wall and coupling attachment nodes. The M1 floor loads applied directly there are 16,535.872 kN. The remaining **109,451.726 kN** reaches those nodes through beams, braces and slab panels. Sum the signed vertical end forces at that cut. Beams bring 92,817.877 kN, braces bring 1,532.056 kN and slabs bring 15,101.793 kN. Dividing the beam force by the arriving force gives 84.802571%. The reference floor finish row in `M1/09_SOFTWARE_DIAGNOSTICS/LOAD_PATH/Gravity_Load_Path.csv` gives 84.802573%.

The saved `slab_brings_percent` field numerically represents **slabs plus braces** at this cut. This inference comes from the signed end forces and the reference CSVs. Across all 21 comparable finish, partition and live rows the absolute difference between the two beam percentages stays under 0.000030 percentage points. The reference self-weight row includes other members and the wall row uses a line load. Neither row represents the isolated slab self-weight.

| Layout | Arriving by beam % | Arriving by brace % | Arriving by slab % | Column share of all base reactions % |
|---|---:|---:|---:|---:|
| M0 | 86.185 | 0.000 | 13.815 | 58.587 |
| M1 | 84.803 | 1.400 | 13.798 | 58.267 |
| M2 | 86.185 | 0.000 | 13.815 | 58.587 |
| M3 | 83.070 | 3.140 | 13.790 | 58.549 |
| M4 | 84.461 | 1.732 | 13.807 | 58.801 |
| M5 | 81.291 | 4.936 | 13.773 | 58.548 |
| M6 | 83.614 | 2.584 | 13.802 | 58.966 |

The last column uses a separate cut at the foundation. It is the sum of 18 column support reactions divided by all 32 support reactions. M0 and M2 agree under these isolated static loads because M2's dampers provide no static stiffness.

## Verification and limits

Each layout's bundled runtime assembled a first-order linear model in a temporary folder. Five independent one-at-a-time right-hand sides used the same elastic stiffness factorization. The runner removed the ordinary gravity patterns and checked the load factors for every saved state. A separate combined state permits a direct comparison with the sum of the four isolated states.

For the 35 solutions, the maximum absolute vertical support-sum error was below 4.68 × 10⁻⁸ kN. The largest free nodal imbalance after diaphragm condensation was below 2.07 × 10⁻⁹ kN and 1.03 × 10⁻⁹ kN·m. The beam-only nodes with embedded transfer elements had zero vertical contribution from those ties. Vertical force crossing the three arrival paths agreed with the remaining applied load to within 2.43 × 10⁻⁷ kN.

Under `Slab_Transfer_550/Path`, see `Transfers.csv` for both cuts and comparison columns, `Storeys.csv` for first receivers by floor, `Supports.csv` for the six reaction components, and `Superposition.csv` for maximum discrepancies. Each layout includes the geometry and five response snapshots with the original solver tags. In the superposition table, translational and rotational displacement differences are in metres and radians, while force and reaction differences are in kN and kN·m.

This check isolates linear gravity transfer. It does not demonstrate mesh convergence, replace the full gravity or second-order analyses, or establish strength or code acceptance.
