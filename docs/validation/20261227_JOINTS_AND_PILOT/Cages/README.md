# Coupling-beam anchorage and opening steel • M0–M6

**Status HOLD.** This is a geometry and fixed-demand alternative for Common550_CHS406x20_P36 schedule 20261226_235303. The production models retain the original cages. Matching SHA-256 checks for seven models and schedules and equality of the wall and coupling schedules allow one geometry register for all layouts. The opening locations, 600 mm wall, central 36 mm vertical plate and 600 × 1,500 mm beam remain fixed. Cross-sections and coordinates use mm. Steel is Fe500 and concrete is M45.

## Diagonal cage trial

There are four headers at every level. All 100 share two columns of bars per diagonal, with the rising diagonal in the lower global Y leaf and the falling diagonal in the other leaf. The plate stops at the opening. Each anchorage stays in one 282 mm concrete leaf. No plate hole, shorter anchorage or added rooftop block is assumed.

| Levels | Steel per diagonal | Angle | Outer cage | Links along diagonal | Overlapping link sets |
|---|---:|---:|---:|---:|---:|
| 1 | 16Ø25 | 25° | 120 × 420 | Ø16 @ 45 | 2 |
| 2–8 | 18Ø32 | 21.25° | 126 × 574 | Ø12 @ 40 | 4 |
| 9–11 | 14Ø32 | 24° | 138 × 458 | Ø16 @ 50 | 2 |
| 12–15 | 10Ø32 | 27° | 138 × 330 | Ø16 @ 50 | 2 |
| 16–18 | 14Ø25 | 26.25° | 120 × 370 | Ø16 @ 50 | 2 |
| 19–20 | 6Ø32 | 30° | 138 × 202 | Ø16 @ 50 | 1 |
| 21–24 | 4Ø32 | 31.75° | 138 × 138 | Ø16 @ 50 | 1 |
| 25 | 12Ø32 | 10.25° | 138 × 394 | Ø16 @ 50 | 2 |

[Diagonal_trial.csv](Diagonal_trial.csv) places both work gaps explicitly. The old check reserved only one. In this trial 60 transverse exceptions become zero, with at least 32 mm each side of the cage, and all four roof headers retain 61.49 mm from the upper outer envelope to the roof. The least cover to a horizontal beam edge at a jamb is 50.04 mm. A bend inside radius of two link diameters, a 40 mm cover target and the 25 mm placement gap are trial assumptions. Check the actual bender, allowable bend diameters, aggregate, tie-hook tails and erection tolerance. Shared rows require staggered hoops. At 40 mm pitch two overlapping Ø12 sets offset by half-pitch leave only 8 mm between adjacent hoops locally. Casting access and link routing remain critical.

[Bar endpoints](Straight_bars.csv) give 2,448 straight bars per layout in global coordinates. The minimum extension of every bar along its axis is 54 diameters. A common cut plane perpendicular to each bundle adds half the outer height times tan(α) to the axis length at each end. The [distance audit](Clearance_audit.csv) checks centre lines and diameters, with 25 mm minimum clear within a header and 386.04 mm between distinct headers over 4,950 pairs. This excludes other reinforcement, joint steel, boundary steel shapes, slab reinforcement and welds.

## Limits of the strength calculation

See [NBC 105:2025 Annex A §§4.3 and 4.4.3, Table 4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) and [§§5.3–5.6](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102), printed pp. 67–69, 74 and 78–80. Table 4.3 gives 36 bar diameters at Fe500/M45, increased by 1.5 for diagonal embedment. The link area screen uses Eq. 4.3.3 with the project's surrogate gross section of cage plus 40 mm cover all round. Confirm its applicability, hoop subdivision, actual hook geometry and confinement testing.

The archived diagonal design maximized (V/sin α + |N|/cos α) × 1000 / (1.74 fy), where V is the larger of shear and 2|M|/span for that same action pair. The N term is a project equilibrium extension. Reproducing the recorded controlling pair checks the input. Multiplying the saved maximum area by max(sin αold/sin αnew, cos αold/cos αnew) bounds all saved combinations because both terms are nonnegative. Worst trial bound is **0.945916**, below the chosen 0.95 screen. This bound applies to the previous forces only.

**Do not assign the previous hinges to this detail.** The shallow roof diagonal and changed areas alter axial restraint, shear response, chord rotation, strength and stiffness. At the roof even the projected cages overlap in elevation and rely on separate leaves. Rebuild and calibrate sections, confinement, hinges, slip and joint eccentricities. Reconcile the approximately 27.14 t increase in straight diagonal steel against the mass model, deduct any displaced or already included material, then recalculate gravity, P–Delta, periods, MRSM, adjacent-member capacities and nonlinear response. Separate IS shear checks remain open.

## Wall and pier effects

[Pier masks](Pier_masks.csv) exclude stud centres on both faces from projected rectangular anchorage envelopes plus the 16 mm head radius and 25 mm work gap. This recalculation uses the prior proposed grid of Ø19 × 160 studs with 32 mm heads. It leaves 153,368 trial studs per layout. The maximum equal-share steel-only ratio is 0.85026 using 0.6 × 345 × 1.1 × 36 × pier length divided by total shank resistance at 0.75 × 0.65 × 450 MPa. Recheck newly exposed locations and missing-stud bands. No concrete, anchorage, pryout, weld, cyclic slip or composite-action approval follows. See [AISC 341-22 §§D2.8 and H6.6d](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181).

[Opening trim sensitivity](Opening_trim.csv) assumes two Ø20 @100 web curtains, 20 interrupted lines per face over the width and 23 over the height. Verify the exact grid phase. With no duplicate credit, provide 3,142 mm² per face at each jamb and 3,613 mm² per face at each horizontal edge, rounded up here to 10 and 12 Ø20 respectively. The 45 lower end cages already exceed the practical 4% target at 4.021% gross. The NBC §5.3 upper limit is 6%. Packing all extra vertical trim inside the nominal end zones would raise 20 lower pier rows to **6.639%**.

[Trim trial](Trim_strips.csv) reserves 10 additional full-height vertical Ø20 per face immediately beyond each nominal boundary zone, interleaved at 25–30 mm clear in wall strips. Each row retains the existing main steel area in that strip. No other steel is credited. Confirm the end-bar positions, remaining web at Y12, tie intersections, laps and acceptance of the distributed width as edge reinforcement. The two 12Ø20 horizontal bands would require 720 mm straight tension embedment beyond each jamb. In a single layer with 15 continuing rows, 39 rows at 45 mm centres need 1,730 mm including one bar diameter and two 40 mm covers. That exceeds the 1,500 mm header depth. Resolve actual terminations, a separate layer or a redesigned cage, plus the first-level sill, before release. This check does not change the 100 short-pier proportions.

## Recheck

Use Python 3.12 in this folder. Run `python -B test_diagonal_fit.py`, `python -B diagonal_fit.py "<path to Common550_CHS406x20_P36>"`, `python -B audit.py` and `python -B trim.py`. These scripts regenerate trial CSVs in this folder alone. Keep the input [hash register](Sources.csv) with them.


## Separate horizontal row alternative • excluded from the baseline and the hinge model

[Horizontal_trial.csv](Horizontal_trial.csv) replaces only the proposed **horizontal row pattern** at the 1,500 mm header/jamb band for a geometric trial. Each wall face reserves 28 distinct Ø25 slots at 50 mm centres, first and last 75 mm from the band edges. The 12 main slots provide 5,890 mm² per face against the existing 4,712 mm². Their largest pitch is 150 mm. Even locally the ratio 491/150 exceeds 314/100. The other 16 slots are split between two edges. Eight Ø25 per edge give 3,927 mm² per face against a 3,613 mm² interruption target. The roof has no opening above and leaves the eight upper trim slots unused. Keep 900 mm straight tension development each side of a 2,000 mm clear opening. The first-level lower sill needs its own detail.

Move the vertical curtain in by 5 mm continuously with no local kink to keep 40 mm outer cover at the new horizontal row. Maintain the diagonal coordinates unchanged. The least diagonal hoop-to-curtain gap falls from 32 to **27 mm** and horizontal row clear spacing is **25 mm**. These meet only the assumed working gaps. Check aggregate, dimensional tolerances, changed vertical bar effective depth, ties and hooks, plate boundary shapes, slab bars, joint faces and the transition to the remaining web steel. Main slots represent a jamb reservation. Do not automatically carry the wall web pattern through the coupling beam or assume its full horizontal anchorage. Recheck horizontal shear, interruption counts, construction joints and effects on coupling stiffness in the revised model.

Mass sensitivity at 7,850 kg/m³ per layout is +3.33 t for main horizontal replacement in two 900 mm jamb strips at each of 100 headers, +45.92 t for the 196 new horizontal edge sets × 2 faces × 8Ø25 × 3.8 m, and +37.49 t for 200 jambs × 2 faces × 10Ø20 × 3.8 m. These estimates ignore splices, hooks, transfers, first-level sill, curtain transitions and any steel already included in the density or schedule. They are not quantities for procurement or direct addition to dynamic mass. Run `python -B horizontal.py` after `diagonal_fit.py` to recheck this alternative.
