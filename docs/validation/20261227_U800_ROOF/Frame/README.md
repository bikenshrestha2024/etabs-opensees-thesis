# U800 frame design for M0 to M6

The adopted frame has 800 × 1,000 mm beams and 1,300 mm square columns. Reinforcement is Fe550 and concrete is M45. This directory describes the common frame schedule and its linear design checks. Detailed routing, development and independent engineering acceptance remain open. No earthquake history ran here.

## Reading the design

- Result.csv summarizes strength and projected clearances. Beams.csv covers each top and bottom zone. Outer and inner are counts in separate layers, measured inward from the named face. The outside row centre lies at 41 + inward_mm + half a diameter. A second row has a centre spacing equal to its diameter + max(25 mm, diameter) + extra_gap_mm. Effective depth uses the area centroid. The side steel is separate.
- Columns.csv lists every storey. Use its cage key with ColumnCoordinates.csv for actual longitudinal bars. Cage D mixes 44 bars of 40 mm with 12 of 36 mm. The 56 individual coordinates determine section resistance. The physical hoop and cross-tie arrangement still needs detailing, including confinement at steel receivers. Column links are 12 mm at 75 mm or 10 mm at 60 mm in D. The confinement calculation uses a 300 mm cell limit. Link shear strength uses the project's 415 MPa stress cap. A D cage needed below an outrigger continues through the level 13 joint to storey 14.
- Joints.csv gives the moment hierarchy and shear checks. The roof waiver applies to hierarchy only. Lanes.csv tests aligned beam tracks against both adjoining column cages, at contact and at 25 mm clearance. These are local envelope coordinates. They do not establish through paths at unlike faces or laps. Crossings.csv tests orthogonal beam layers at columns. WallCrossings.csv separately identifies intersections if orthogonal bars run through a wall corner.
- Sources.csv records the model and action digests, all 49 combinations per layout and each isolated quarter-frame solve. Its gravity_kN field is the model's gravity for seismic mass before excluding restrained locations. The full 1D + 1L check includes 720 kN of roof live load. The separate capacity-shear gravity uses D + 0.5L. Seismic weight uses D + 0.3 times ordinary live load without roof live load. Refer to the adjacent Build/Weights.csv ledger.

## Calculation basis

The common design uses the signed ULS and SLS static and spectrum combinations and the quarter-frame actions. The 2.75 factor is uncapped on adjacent earthquake axial force and bending where the relevant layout has an active brace. The buckled-brace residual is 0.30 in the project sensitivity. Analysis shear, capacity shear and apex pull are compared before applying a 1.05 shear reserve. A separate 1.05 moment reserve is applied before concurrent torque. Demand.json captures the resulting load quantities and Recheck.json the prescribed-steel recheck.

The sway term uses 1.4 times the governing opposing end-strength sum divided by 4.70 m between columns, or 5.05 m at a return wall. Mesh edge directions confirm both wall directions at the 200 corner spans and 50 central T spans. The 5.05 m assumption changes the sway term alone. The force stations, simple gravity and apex mechanism use the original model convention. Verify wall-face transfer before detailing. The beams and columns use the project interaction and shear functions in components/nbc105/rc_section_design.py with the supplementary IS 456 strength basis.

[NBC 105:2025 Annex A §§2.1–2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81) requires Fe550 TMT bars with elongation above 14.5% and actual ultimate-to-yield or proof stress ratio at least 1.15. Verify supplier test evidence. For exterior joints, Lanes.csv records the equation value and 12-diameter tail separately under [§4.4.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=95). The [§4.4.3 straight-bar table](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) has no Fe550 entry. Straight development, couplers, bends, terminations into plated walls, tolerance and concrete placement remain unresolved.

## Reproduction

Run with assertions enabled from the project repository at 108cdd008f6600a48dcbff54eb7033f3b602a1f1. Keep the Frame directory beside U800 and Build. The first command uses synthetic actions only. The second consumes all seven completed models and signed action folders and regenerates the schedule. The last repeats the coordinate and strength audit.

~~~text
python -B ../outputs/Roof800/Frame/test_frame.py --integration
python -B ../outputs/Roof800/Frame/recheck.py
python -B ../outputs/Roof800/Frame/verify.py
~~~


## Outcome of the signed-action recheck

All 1,786 zones on 750 beams and 450 column storeys meet the programmed strength limits. The 900 joint directions clear shear. Of those directions, 864 clear the hierarchy rule and the remaining 36 have the roof waiver. The minimum nonroof ratio is 2.4170. The largest joint shear divided by the calculated concrete strength is 0.9714.

| Check | Governing location | Result |
|---|---|---:|
| Beam link utilization | 1126 start, level 25 | 0.999792 |
| Beam flexure utilization | 805 end, level 5 | 0.999342 |
| Beam shear stress | 403 end, level 13, eight 36 mm bars per face | 3.994443 MPa out of 4 |
| Apex pull utilization | 525 middle, level 25 | 0.998567 |
| Column biaxial utilization | 230, M5 | 0.928951 |
| Maximum column utilization including links | D cage | 0.937567 |

The 3,572 beam faces include 3,076 with 40 mm bars and 496 with 36 mm bars. Thirty-two faces use a second layer. Cage A has 20 bars of 36 mm, B has 28 and C has 48. D has 56 mixed bars and reaches 3.99447% gross steel. The schedules count 11,638 main beam bars across zone assignments and 16,792 column bars across storeys. Do not interpret repeated assignments as a cut list or a weight saving.

All 1,800 projected beam-face envelopes have room for the required number of tracks at 25 mm clearance to longitudinal column bars. All 900 orthogonal column-joint bands clear in projection, with 64 below the 25 mm coordination target. The minimum projected gap is 3 mm at level 12. There are 290 differing opposing faces, 1,100 terminal faces and 26 column transitions. At wall corners, 24 out of 200 projected bands overlap, eight each at levels 12, 13 and 25. Resolve the actual hooks, transfer details and three-dimensional tolerances before construction use. The independent audit rebuilds beam resistance, shear stresses, the column interaction at each recorded peak and the projection counts. It shares the project's underlying concrete and steel laws.
