# Four storey 13 receivers

## Decision

Reanalyse R1168 only after resolving the transfer details. The wall ends are 287 END, 295 START, 321 END and 331 START. All four meet L-wall nodes. Opposite ends connect to exterior columns. Every row remains held. No connection capacity, nonlinear verification or construction approval is implied.

| Section trial | Clear span, mm | Wall, middle, opposite bars per top/bottom face | Side bars per side, mm | Peak section ratio | Governing consideration |
|---|---:|---|---|---:|---|
| S1150 | 4,675 | 9/9, 5/13, 5/5 | 28, 28, 28 | 1.02754 | Original brace lever fails equivalent shear |
| S1168 | 4,675 | 9/9, 5/13, 5/5 | 28, 25, 28 | 0.99465 | Depends on side steel for flexure |
| S1175 | 4,700 | 9/9, 5/13, 5/5 | 25, 28, 25 | 0.99627 | Requires flush column seat and leaves zero span allowance |
| R1168 | 4,675 | 9/9, 7/13, 7/7 | 20, 20, 20 | 0.99465 | Same shear constraint as S1168, lower sensitivity to side-bar participation |

The number after S or R is both width and overall depth in mm. Every short trial uses M45, Fe550 and 40 mm main bars. Centres are 76 mm from either face, allowing 40 mm cover, a 16 mm link and a 20 mm bar radius. The side bars lie at quarter-depth intervals. See RobustFit for R1168 and FitShort for the S alternatives for the actual nesting, intersections, tails and head constraints. Eight effective 16 mm legs at 75 mm are assumed throughout. Their hook engagement, first link within 50 mm, side-bar anchorage, splices, local bearing and torsion routing remain to be demonstrated.

## What was checked

- LocalActions and StationActions preserve the 49 Review 35 input cases per layout as 25 grouped envelopes including sign reversals. Forces come from Preview50, sections from Trial F and these local alternatives. Beam axial terms at the checked stations were below 1e-8 kN. None of these ratios represent NLTHA acceptance or a solved revised building.
- ShortMethods separates gravity, ESM and MRSM flexural comparisons. SLS values use the same strength denominator and are diagnostic only. The maximum R1168 ratios excluding side bars from resistance were 0.05647 for gravity, 0.89689 for ESM ULS and 0.72170 for MRSM ULS. Removing side steel from S1168 instead gives 1.24703 for ESM ULS. In the alternate R1168 comparison the full beam strength is retained for sway shear and column hierarchy. Each summary reports independent maxima. The layout and beam identify the row governing the overall section maximum.
- The project procedure applies a 1.05 multiplier to absolute bending demand with an equivalent torsion term of 2T/1.7 for square sections. The transverse envelope is 1.05 times the greatest of direct, gravity plus 1.4 times the opposing end capacities divided by clear span, and the active brace pull reaction plus gravity. The CHS 406.4 by 20 mm tension-only imbalance uses 1.25 times 345 MPa times tube area projected vertically over a 3.8 m rise and 3 m run. The pull is 8,217.71 kN on the affected M1, M3 and M5 beams. The original 3.00/2.35 m levers govern the conservative check. Columns prefixed seat_ instead assume rigid transfer planes. Neither estimate verifies simultaneous yielding or a damper force history.
- For R1168, the maximum equivalent shear is 0.99465 of the project 4 MPa screen. The gain from rigid seats is conditional. The 4,675 mm gap exceeds four times 1,168 mm by just 3 mm. The 1,250 mm alternatives in Candidates and Transfer are diagnostic. Their depth exceeds one quarter of the projected 4,700 mm clear span.
- The wall force station is the node. The 300 mm nominal wall face and 650 mm projected seat were interpolated independently from archived segment actions. Equivalent moment at the seat plus 0.35 times shear bounds the moment at the nominal wall face for this sensitivity. Dividing by the separation between face groups estimates a reversible force couple. This calculation supplies no actual connector, concrete or plate resistance. The design and enhanced bar forces use 0.87 and 1.25 times nominal yield respectively. Bond lengths in Transfer assume a deformed-bar stress denominator of 4 times 1.9 times 1.6 MPa. A 12-diameter tail alone does not prove development.
- ShortJoints and RobustJoints use the same frozen square-column resistance on both X trial rows in Span/Joints. The opposite node has a single Y beam. Its strength is computed here, independently of the transverse X beams. Minimum R1168 column-to-beam ratio is 2.31155. Joint demand uses the project column-shear estimate 1.4 times beam strength divided by 3.8 m. The ratio is 0.35056 assuming confinement on three faces and 0.59373 assuming neither this confinement nor column-shear credit. The latter is a sensitivity. Actual signed column shear, confinement, both collectors, anchorage into the wall and the redesigned force path still need verification.

## References and reproduction

[NBC 105:2025, Annex A, clauses 4.1 to 4.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83) covers geometry, reinforcement, shear and joint checks. Force reduction, the brace imbalance case, projected seats, transfer forces and nominal joint-shear proxy follow the project screening assumptions. See tools/preview50_sizing/replay.py, docs/validation/20261228_TAPER17/Cage17/check.py and components/nbc105/rc_section_design.py.

Use a fresh Beam output folder under Study37. Run from the project checkout with the indexed Review 35 sources, original studies and sibling Span outputs available. The writers reject an existing destination. To repeat calculations from the two action tables without creating files, omit the write flags and retain --robust for R1168.

```text
python -B ../outputs/Study37/Beam/extract.py
python -B ../outputs/Study37/Beam/stations.py
python -B ../outputs/Study37/Beam/sections.py --write
python -B ../outputs/Study37/Beam/short_sections.py --short-write
python -B ../outputs/Study37/Beam/short_sections.py --robust --short-write
python -B ../outputs/Study37/Beam/short_joints.py --joint-write
python -B ../outputs/Study37/Beam/short_joints.py --robust --joint-write
python -B ../outputs/Study37/Beam/short_methods.py --method-write
```
