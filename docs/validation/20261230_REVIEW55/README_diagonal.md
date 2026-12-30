# Review 55 · Diagonal RC coupling beams

**Two diagonal groups on opposite sides of the central plate do not provide a complete solution in a 600 mm wall.** At the original trim the 145 mm first-storey plate leaves only 85.5 mm for the outside width of each cage. At 2,000 mm header depth the best projected arrangement in this strip still exceeds the in-plane reference. The thinner existing plate improves the comparison but cannot close the confinement and lateral equilibrium checks.

## Combined revision

The tables below isolate the plate change at the original T1 edge and M45 confinement assumptions. The CSV plan **Revised** then applies the wider wall restraint, stronger storey concrete and 415 MPa confinement allowance. An outer reserve of 102 mm includes 40 mm cover, a Ø20 horizontal bar, a Ø20 tie and one Ø22 boundary bar. At S1 the remaining 75.5 mm is below the tested minimum 81 mm. Even this ignores the rear row. The Ø20 at 75 web calls for a replacement allowance of 10,681 mm² per horizontal edge, or 22Ø25, over the original 2.5 m opening. The vertical trim proxy uses Ø22 at 100. Among the 150 revised level and depth rows there are six width gaps, 20 confinement gaps and 124 rows meeting only the relaxed gross pitch rule. None clears the tighter checks. Retained and Candidate both use the original 550 MPa confinement reference to isolate the effect of plate thickness alone.

## Direct comparison at storey 1

The retained schedule uses 55 mm at levels 1–5 and 36 mm above. The candidate uses 145, 110, 75, 55 and 55 mm, then 45 mm through level 14 and 36 mm above. The comparison holds the saved RC actions fixed. All diagonal sizes and counts below refer to **each** group.

| At 2,000 mm depth | Retained, 55 mm | Candidate, 145 mm |
|---|---:|---:|
| Available cage width | 130.5 mm | 85.5 mm |
| Most favorable in-plane comparison | 24 Ø32 at 21.30° | 38 Ø20 at 16.89° |
| Own hoop and pitch | Ø10 at 35 mm | Ø8 at 35 mm |
| Conservative pitch limit | 32.625 mm | 21.375 mm |
| Straight anchorage length sensitivity | 1,900.8 mm | 1,188 mm |
| Seat margin after projection | 10.4 mm | 659.7 mm |
| Concurrent sampled comparison | 0.95608 | 1.88336 |
| Independent bound by beam | 1.00216 | 1.96537 |
| Independent bound over storey | 1.00371 | 1.96851 |
| Inferred lateral moment from the two diagonals | 1,541 kN·m | 2,356 kN·m |
| One side's steel moment reference | 291 kN·m | 291 kN·m |

The two arrangements require the more generous interpretation of pitch. No such relaxation is credited as a pass. At record time 8.455 s the common T1 M0 Loma Prieta XY beam 722 gives simultaneous magnitudes V = 5,100.58 kN and N = 1,965.55 kN. An intentionally optimistic first-storey sensitivity strips away all vertical trim, hoop depth, anchorage limits and bending demand. Even with only 40 mm cover, two columns per group and the entire 2,000 mm depth, the best V–N comparison among the listed diameters is **1.11046** with 50 Ø20 at 20.45°. The 145 mm strip cannot fit Ø22 with two columns, Ø8 ties, 25 mm gap and the bend allowance. The conclusion at this location does not rely on the projected trim layers.

## Depth, anchorage and opening geometry

| Depth mm | Opening at ordinary floors mm | Opening at 13 and 25 mm | Candidate levels clearing the conservative in-plane and core-pitch checks | Maximum gross IS comparison |
|---:|---:|---:|---|---:|
| 1500 | 2500 | 2300 | 23–25 | 2.181 |
| 1600 | 2400 | 2200 | 18–25 | 2.045 |
| 1700 | 2300 | 2100 | 18–25 | 1.925 |
| 1800 | 2200 | 2000 | 11, 13–25 | 1.818 |
| 1900 | 2100 | 1900 | 11–25 | 1.722 |
| 2000 | 2000 | 1800 | 11–25 | 1.636 |

These rows require the conservative level envelope. The project’s separate IS 16700 comparison uses 2 MPa and full depth, so it is already a lower bound on shear stress use. See Review 53 for the comparison basis. The 1,200 mm cap on main beams was not applied to the coupling beams. Storey 10 at 2,000 mm reaches 0.99812 sampled and 0.99941 under the same beam's independent bounds, but 1.01099 when different beam maxima on the floor are combined. The last value is an artificial upper bound.

The straight development rule uses 1.5 times the tension length. Table 4.3 gives 36 diameters for Fe500 in M40 and higher. There is no Fe550 entry. The tables report the Fe500 54-diameter basis and the **59.4-diameter Fe550 sensitivity** after multiplying by 550/500. All strength calculations use Fe550, subject to the material assumptions in Annex A. No Ø40 case fits the complete projected path. Some Ø36 cases fit only with few bars and substantial slope. The 1,920 mm seat deducts 40 mm at each end from a 2 m allocation. In the shared 4 m pier the two adjacent headers use separate halves. `shared_pier_remaining_mm` gives the gross separation of projected tips before reserves.

For cage stack height H normal to the bar direction and angle α the furthest face ordinate is 1,000 tan α + H/(2 cos α). The horizontal allowance is the development path projected on plan plus H sin α / 2. The latter is a conservative allowance for the tip spread. The vertical path adds the development length times sin α. At intermediate levels the limit is half the 3,550 mm minimum centroid spacing for adjacent depths in the sweep. At the roof the path must remain below the top cover. For the 2,000 mm roof header this forces the strongest projected option down to 9.59° and leaves essentially zero roof reserve. The test includes ±0.1° angular tolerance. A zero projected margin provides no construction tolerance.

## Confinement and side reinforcement

* All groups have two columns with at least two rows. The grid checks Ø16, 20, 22, 25, 28, 32, 36 and 40 bars with Ø8, 10, 12 and 16 ties. The assumed minimum clear gap is the larger of one bar diameter and 25 mm for 20 mm aggregate. An additional sweep raises clear distance between diagonal bars to at least 40 mm. Main bar bend allowance is at least 4 mm total at the two corners. Link spacings start at the smallest multiple of 5 mm leaving 25 mm between successive ties. Narrow strips can therefore fail the pitch check even when the hoop area is adequate.
* Each group has its own outer hoop and a transverse cross-tie at every intermediate bar row. A 135° hook tail of at least 6 tie diameters and 65 mm must project inside the hoop. The calculation checks the space for that tail, with no claim that adjacent hooks can be bent and placed in three dimensions. The largest laterally restrained leg is checked against 300 mm. Ash uses the larger expression of Annex A Eq. 4.3.3, overall core area wH, projected gross area (w + 80)(H + 80), and Fe550 ties. `Core pitch` uses the smaller hoop dimension divided by four, subject to eight bar diameters and 100 mm. `Gross pitch only` uses a local cover allowance in that dimension. The latter is an optimistic sensitivity to the definition of Bc in a diagonal strut.
* The wall face zone in the recorded T1 schedules is 72–92 mm. After deducting that zone and two 25 mm clear spaces from each net half-wall, opposite groups have distinct paths past the continuous plate. The widest permissible hoop is used to test spacing. This preserves the crossing in plan only. Through-ties, return hooks and opening bars may intersect the existing wall cage.
* A separate Ø10 perimeter link allowance, 40 mm clear cover and Ø12 bars at most 200 mm apart on each side reserve side steel. The minimum 0.1% side area comparison is satisfied. All seven T1 schedules show Ø20 at 125 mm horizontal steel on both faces of the X walls. The calculation reserves half the interrupted horizontal steel at each horizontal edge, using Ø25 replacements distributed on both sides of the plate. It retains the prior 1,500 mm opening-header datum for this reservation. At storey 1 the allowance is 6,283 mm² per horizontal edge, at least 13 Ø25. Four layers fit the projected 145 mm plate case and three the 55 mm plate case. The full-height vertical replacement is only estimated from the adjacent web steel. Continuity, actual interrupted end bars, development of the horizontal trim and horizontal wall cuts remain open.
* **Lateral equilibrium matters.** For group offsets ±e, with axial components in opposite directions producing the vertical shear, the inferred weak-axis couple has magnitude e V cot α. The axial action also creates torsion e N tan α. The CSV subtracts even the largest archived counteracting magnitudes to indicate a possible unresolved remainder. This comparison assumes the two groups alone transmit the in-plane actions. It cannot establish the division between steel, concrete and the jamb. For the strongest candidate cages at all six depths and all 25 levels the indicated weak-axis remainder exceeds the simple side-bar couple reference. No additional concrete or trim contribution is credited. This is a reason to retain a lateral balance flag, not proof that the existing RC hinge failed.

## Record scope and reproducibility

The in-plane comparison uses the shear equivalent of the larger of V and absolute face moment divided by the 1 m half-span. The absolute N contribution is added using the horizontal diagonal components. Capacity denominators are 1.74 fy As sin α and 1.74 fy As cos α. Keeping the top of the header fixed adds an N times centroid shift allowance to moment. The interaction is a conservative equilibrium screen. NBC specifies the diagonal shear expression and requires all three actions to be resisted. It does not prescribe this particular additive comparison. [NBC 105:2025 Annex A §§2, 4.2.3, 4.3, 4.4.3 and 5.5–5.6](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102). The spacing and side-area assumptions draw on the [Indian Railways aggregate guidance](https://rdso.indianrailways.gov.in/works/uploads/File/Pamphlet%20on%20Quality%20assurance%20for%20aggregates%281%29.pdf) and the [Tamil Nadu government building guide](https://tnrd.tn.gov.in/buildings_design/Buildings.pdf#page=72).

The script uses the shared archival reader for 59 completed windows, 5,900 beam records, 1,790,900 simultaneous samples and 46,200 ULS faces. It keeps measured sample magnitudes separate from independent per-member peaks and the more conservative floor box, including elastic actions. CQC components are envelopes. The old RC hinge limited the measured shear. No revised building has been solved.

Run `python -B -X utf8 docs/validation/20261230_REVIEW55/diagonal55.py` in the repository. The shared writer creates missing CSVs and checks existing bytes. `DiagonalLevels55.csv` has 450 schedule, storey and depth combinations. It prioritizes projected cage fit, then minimizes the box ratio. The `light_` columns identify the smallest-area alternative clearing that in-plane box with core pitch, where available. `DiagonalOptions55.csv` records 7,200 alternatives grouped by bar diameter and gap rule. Ratios for width or confinement gaps describe hypothetical cages. A blank option indicates that no straight angular path in the tested set satisfies the geometry.
