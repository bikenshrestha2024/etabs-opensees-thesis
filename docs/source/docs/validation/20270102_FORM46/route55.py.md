# route55.py

[Source](../../../../../docs/validation/20270102_FORM46/route55.py) · [Bar lines](../../../../validation/20261231_BEAM_BARS/Tables/Lines.csv) · [Column fit](../../../../validation/20261231_BEAM_BARS/Tables/Column_Fit.csv) · [Section calculation](../../../components/nbc105/rc_section_design.py.md)

## Placement study

The current schedule has 58 insufficient single-layer positions at 28 beams among 2,500 end and face checks. The study follows all 18 affected lines through 34 members and checks all 108 face and end combinations at their columns. The M0 geometry and latest bar lines are common to M0–M6. Each line carries the same two horizontal courses through every span. Bar sizes, counts, column positions, outside course levels, hoop diameter and pitch remain fixed. No model files change.

**Beam routing** measures x from the centreline across the beam. Insets are distances from the respective concrete face to the near surface of a bar. The original slots come from the published fit table. Conflict refers to those original slots. The study checks main bars against the projected vertical bars of the columns above and below each joint. The new secondary level also clears the perpendicular beam bars, including the new secondary level where both lines change. The 5 mm allowance follows the [project placement screen](../../../../validation/20261231_BEAM_BARS/line_bars.py). It requires separate review for fabrication tolerance.

| Original bars | Primary + secondary | Original insufficient positions |
|---|---|---:|
| 5Ø32 | 3 + 2 | 10 |
| 6Ø32 | 5 + 1 | 16 |
| 6Ø36 | 5 + 1 | 8 |
| 8Ø28 | 7 + 1 | 16 |
| 8Ø32 | 5 + 3 | 8 |

The smallest projected column gap is 6.2 mm. New perpendicular clearances start at 5 mm. Existing primary courses can touch at perpendicular crossings. Clear vertical separation between parallel courses is at least 32 mm. Outer horizontal gaps span 28–142 mm. Where there are adjacent secondary bars, their clear gaps span 128–132 mm. Both courses meet the project’s 150 mm guide, which uses the Fe500 reference in IS 456 Table 15.

For the 28 face and end rows with five bars, including the adjacent bottom Ø28 bars, the study places three bars at −140, 20 and 190 mm and two at −140 and 20 mm. Study x gives the combined lateral centroid of the main bars. It moves from −4.4 mm for Ø32 or −4.0 mm for Ø28 to −10 mm, retaining the same sign. At the transition between six and eight column hoop legs, the projected Ø32 beam bars fit only within 23.3 mm of centre or at absolute offsets of 135.8 to 195.9 mm. Two bars in opposite flanks exceed the spacing guide. Two vertically aligned layers with a centre and one flank repeated leave at least (2 × 135.8 − 195.9 − 2 × 23.3) / 5 = 5.82 mm eccentricity.

Confirm weak-axis response, Fe550 crack control, aggregate size, side-bar continuity, actual tie legs, torsion, stirrup corner restraint, joint anchorage and wall terminations with the designer. The moved bars leave the existing outer hoop corners without their original support. A coordinated cage drawing is required before adopting any route.

## Sectional effect

The main layer centroid moves inward by the separation between layers times the proportion of bars in the second layer. For beam 321 both courses use Ø32 bars. The new centroid moves by (147 − 73) × 3 / 8 = 27.75 mm and effective depth falls from 1,061 to 1,033.25 mm. At START the projected column gap is 17.1 mm and the secondary crossing gap is 6.286 mm.

**Routing strength** compares both bending senses for all 90 affected zones using the project’s M45 and Fe550 design stress calculation at zero axial force. Side bars retain their tabulated coordinates. The installed column gives the baseline capacity of the latest line schedule. Retained is study capacity divided by baseline capacity. The 180 comparisons retain 95.74–99.81%. The beam 321 START hogging value falls from 4,541.87 to 4,364.99 kN·m and sagging falls from 4,648.63 to 4,471.62 kN·m.

This is a geometric and sectional sensitivity only. A change in bar positions, effective depth or confinement can alter the nonlinear response. The original saved cover crossing remains on record. No new earthquake response or joint qualification follows from the study.

`SCHEDULE` fixes the study to the bars of 31 December 2026. Four beams of storey 13 have Ø36 bars since 2 January 2027. In the two-layer layout these bars have about 4 mm to the crossing bars, and the study aims for 5 mm. See [paired bars](../../../../validation/20270102_PAIR_BARS/README.md).
