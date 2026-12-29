# R1168 geometry at four storey 13 receivers

**Seven Ø40 positions per face line up in all three zones.** The bar centres share the same transverse location and depth. This permits a straight run inside the clear beam. End development, mechanical connections and actual shear transfer are unresolved. The assessment uses frozen geometry from M0–M6. Neither an analytical section nor a queue has been changed.

| Y beam | Wall end and node | Wall X beam | Exterior node | Columns below / above | Exterior X beams | Apex |
|---|---|---|---|---|---|---|
| 287 | End 1308 | 379 | 1307 | 49 / 48 | 351, 361 | 3938 |
| 295 | Start 1309 | 395 | 1310 | 69 / 68 | 413, 423 | 4661 |
| 321 | End 1333 | 387 | 1332 | 209 / 208 | 371, 597 | 6378 |
| 331 | Start 1334 | 403 | 1335 | 229 / 228 | 433, 567 | 6998 |

## Detail to check

The trial is 1168 mm square. Local u follows the X return, v follows the Y wall and z is relative to the beam centre. Each end has its own local signs in Returns.csv. All positions and dimensions below are in millimetres. Bars.csv shows three station sections per beam and the stable path IDs connecting them. Shared.csv lists only the twenty common geometric positions per beam.

* Top and bottom Ø40 centres are 76 from their faces, at z = ±508. The shared seven have u = 0, ±84.667, ±254 and ±508. The wall end has two additional bars per face at ±338.667. The middle has seven top and thirteen bottom, with the lower face occupying all thirteen grid points from −508 to +508. The exterior end uses the seven shared positions on each face. Grid pitch is 508/6 with rounding only for display.
* Three Ø20 bars per side use u = ±518 with z = −292, 0 and +292. The longitudinal steel has 44.667 minimum clear separation. Nominal cover to the outer surface of a Ø16 link is 40.
* Legs.csv describes a possible set of eight straight link axes at u = ±28, ±112.667, ±282 and ±536. They touch the intended longitudinal bars. The smallest gap to a different longitudinal bar is 28.667. This tests only vertical straight portions. The two central legs have 56 between centres and only 40 clear. Treating them as a single close return bend would require separate pin-diameter and hook evidence. Corners, staggered ties, hooks, confinement, load reversal and fit around the heads remain open.
* Stations.csv uses 62 theoretical sections per beam, from 50 to 4625 at 75 spacing. The nearest link is 25 from the apex in plan. Verify the actual damper or brace assembly, gussets, studs and link access there. The model midpoint alone gives no connection envelope.

## Receiving detail

The nominal wall transfer plane is 650 out from the wall node at v = −650. The proposed exterior transfer plane lies 675 from the column centre at v = −5325, 25 beyond the column face. This leaves a clear distance of 4675 and only 3 additional combined projection before reaching 4D. The 1500 end zones have just 850 and 825 left before the nominal middle zone. Verify support positions and rigidity, added-bar cutoffs, development, and build tolerances. The depth and first-link comparisons use [NBC 105:2025 Annex A §§4.1.1(c) and 4.1.3(h)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83). Section 4.1.2(d) requires exterior bottom anchorage to be checked in tension. The geometric tests do not establish code acceptance.

At the two stop planes the minimum nominal clearances to existing X bars are 46.470 at the wall and 71.364 at the exterior. Exterior column bars have 63.415 minimum. These are rounded-envelope gaps from the bars to projected neighbouring steel, before any head, lap, anchor, weld or supporting hardware. The 76 centre offset allows at most a 72 diameter with 40 edge cover alone. A Ø16 link in the same plane reduces that diameter bound to 40. The outer plane, thickness, stiffness, edge distances and actual transfer to the wall and column require a connection design, including cyclic shear, torsion, moment, anchorage and confinement.

Straight extensions through the joint are a different test. Under the assumed centred 55 plates in the 600 gross wall, 13 of 24 wall-end bars would hit the transverse X plate and two of those would also hit the longitudinal Y plate. The original cells have 36 plates above and below the joint. No plate relief, opening or setback was inferred. At the opposite end, extending through the column projects eight of twenty bars into column steel and sixteen into transverse X steel. Counts overlap. The exterior calculation uses the union of recorded Ø36 columns above and below. It excludes any additional joint reinforcement. Both narrowed transverse alternatives and top-flush alignment still produce clashes, as shown in Sensitivity.csv.

## Reproduction

Run robust_fit.py with the original outputs root and an unused destination. It verifies model, cage and wall reference hashes from existing receipts, checks all 28 returns and opposite ends and writes a single common coordinate schedule. Exterior.csv shows raw BRACE frame IDs where present. Device replacement and nonlinear run assignments are separate. Cross-reference the strength screens by the R1168 profile and beam. No other section profile shares these geometry conclusions.
