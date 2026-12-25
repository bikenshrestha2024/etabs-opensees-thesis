# Common sizes with SHS 350 × 350 × 20 braces, M0 to M6

25 December 2026 · NBC 105:2025 · research output, not a design approval

**One set of sizes passes the static and the spectrum design in all seven layouts.** Only the braces and the amount of steel changed since the [sizes of 24 December](../20261224_COMMON_480_SIZES.md). No concrete section grew.

| Element | Size in every layout and storey | Change |
|---|---|---|
| Beams | 480 × 1,000 mm, M45 | Same size, more bars |
| Columns | 1,100 and 1,250 mm square, M45 | Same size, more bars in some columns of M5 and M6 |
| Walls and coupling beams | 600 mm, coupling beams 1,500 mm deep above the doors, M45 | Same size, more horizontal bars |
| Slab | 140 mm | None |
| Steel braces (M1, M3 to M6) | inverted V, **SHS 350 × 350 × 20**, fy 345 | Was SHS 400 × 400 × 16 |
| Dampers (M2, M4, M6) | inverted V, Cd 5,200 kN(s/m)^0.4 | None |

## Why these changes

**Braces.** In the Kobe trials the force of the braces in M3 and M5 stopped at the buckling strength, so a force check showed only 1.05. Their deformation shows that they buckled: the worst brace shortened 2.2 times its buckling deformation. The new tube has 7% more steel and nearly the same stiffness, but a thicker wall. By FEMA 356 (2000), Table 5-7, p. 5-44, it may shorten 3.0 times its buckling deformation after buckling, against 1.4 times for the old one. NBC 105:2025 §9.3.3.2, printed p. 48, asks for such a deformation limit and gives no number. A larger tube would take more force and make storey 13 too stiff compared with storey 12.

**Horizontal wall bars.** Some door piers in storeys 22 and 23 needed up to 26% more bars in the Kobe trials. Every wall now has the bars of the largest shear stress that the section may take, 0.62√fck (Annex A §5.2(3), printed p. 77). No earthquake below that stress can need more.

**Beam bars.** NBC 105:2025 §1.3, printed p. 3, asks that the frames of a dual system carry at least 25% of the base shear alone. The [check of the independent frames](../../../REPORTS/STUDIES/Size480_Frame25/README.md) found 168 to 284 of 500 beams short of bars in every layout. The [bar design](../../source/components/nbc105/reinforcement_design.py.md) now includes this load case, also with the building weight acting on the swayed frame (P-Delta).

**Column bars.** The braces pass their yield force on to the columns beside them (Annex B §6.2, printed p. 94, written for steel structures and used here as a cautious rule). The new tube yields at 7% more force. Six columns of M5 and four of M6 at storey 12 were 3 to 7% short with bars in pairs. A third bar in each corner brings them to 3.91% and 3.99% steel, below the 4% limit of Annex A §4.2.2(c), printed p. 65. The drawings must show that these bars fit and that laps stay below the limit.

## Static and spectrum results

Use is demand over limit, so 1.00 is the limit. Bars are chosen for each member, so a use near 1.00 means that the steel was fitted to the force.

| Layout | Columns | Wall shear stress | Coupling beams | Braces | Dampers | Members that fail | ULS combinations | SLS combinations |
|---|---|---|---|---|---|---|---|---|
| M0 | 1.00 | 0.74 | 1.00 | – | – | 0 | 17 of 17 | 8 of 8 |
| M1 | 0.97 | 0.80 | 1.00 | 0.96 | – | 0 | 17 of 17 | 8 of 8 |
| M2 | 1.00 | 0.74 | 1.00 | – | 0.98 | 0 | 17 of 17 | 8 of 8 |
| M3 | 0.99 | 0.96 | 0.99 | 0.83 | – | 0 | 17 of 17 | 8 of 8 |
| M4 | 0.99 | 0.78 | 1.00 | 0.84 | 0.90 | 0 | 17 of 17 | 8 of 8 |
| M5 | 0.99 | 0.92 | 0.99 | 0.79 | – | 0 | 17 of 17 | 8 of 8 |
| M6 | 0.98 | 0.79 | 0.98 | 0.81 | 0.93 | 0 | 17 of 17 | 8 of 8 |

| Layout | Static drift ULS X / Y (%) | Spectrum drift ULS X / Y (%) | Static drift SLS X / Y (%) | Frame alone X / Y (kN) | Beam bars (t) |
|---|---|---|---|---|---|
| M0 | 0.746 / 1.420 | 0.564 / 0.771 | 0.134 / 0.219 | 6,220 / 6,312 | 155 → 164 |
| M1 | 0.667 / 1.175 | 0.521 / 0.702 | 0.125 / 0.196 | 6,679 / 6,317 | 137 → 155 |
| M2 | 0.746 / 1.422 | 0.564 / 0.771 | 0.134 / 0.219 | 6,225 / 6,320 | 155 → 164 |
| M3 | 0.658 / 1.148 | 0.519 / 0.698 | 0.123 / 0.192 | 6,856 / 6,325 | 135 → 154 |
| M4 | 0.698 / 1.287 | 0.538 / 0.733 | 0.129 / 0.206 | 6,542 / 6,328 | 148 → 162 |
| M5 | 0.659 / 1.144 | 0.526 / 0.707 | 0.123 / 0.190 | 6,988 / 6,338 | 132 → 152 |
| M6 | 0.695 / 1.286 | 0.540 / 0.736 | 0.129 / 0.206 | 6,607 / 6,344 | 148 → 162 |

Drift limits are 2.5% at ULS and 0.6% at SLS (§5.5.3, printed p. 37). "Frame alone" is the 25% of the base shear that the frames now carry without walls and braces.

## Storey stiffness

A storey is soft below 0.70 of the stiffness of the storey above, or below 0.80 of the mean of the three above (§5.4.1.2, printed p. 33). No layout has a soft storey, but **M3 and M5 are only just above the limit at storey 12 in X**. Do not make the braces of storey 13 stiffer without checking this again.

| Layout | Direction | To the storey above, limit 0.70 | To the mean of three above, limit 0.80 |
|---|---|---|---|
| M0 | X | 1.046, storey 12 | 1.095, storey 11 |
| M0 | Y | 1.045, storey 13 | 1.091, storey 12 |
| M1 | X | 0.879, storey 12 | 0.952, storey 11 |
| M1 | Y | 0.891, storey 12 | 0.947, storey 10 |
| M2 | X | 1.047, storey 12 | 1.095, storey 11 |
| M2 | Y | 1.045, storey 12 | 1.093, storey 12 |
| M3 | X | 0.701, storey 12 | 0.819, storey 11 |
| M3 | Y | 0.830, storey 12 | 0.903, storey 10 |
| M4 | X | 0.812, storey 12 | 0.918, storey 11 |
| M4 | Y | 0.945, storey 12 | 1.017, storey 11 |
| M5 | X | 0.702, storey 12 | 0.815, storey 11 |
| M5 | Y | 0.828, storey 12 | 0.900, storey 10 |
| M6 | X | 0.812, storey 12 | 0.915, storey 11 |
| M6 | Y | 0.944, storey 12 | 1.014, storey 11 |

## Nonlinear trials

The short trials of all eight earthquake pairs on all seven layouts run with these sizes and bars since 25 December. The mean of the eight pairs decides (§9.3.3, printed p. 47). Their results come here when all 56 are finished. Until then these sizes are final for the static and the spectrum design only.

## Files

| File | Content |
|---|---|
| [Linear_Results_M0-M6.csv](Linear_Results_M0-M6.csv) | Use, drift, base shear and beam steel |
| [Storey_Stiffness.csv](Storey_Stiffness.csv) | Lowest stiffness ratios |

Reference: Federal Emergency Management Agency (2000), *Prestandard and Commentary for the Seismic Rehabilitation of Buildings*, FEMA 356, Table 5-7, p. 5-44, <https://www.nehrp.gov/pdf/fema356.pdf>.

Code: [bar design](../../source/components/nbc105/reinforcement_design.py.md) · [frames alone](../../source/components/nbc105/frame_quarter.py.md) · [brace limits](../../source/components/nonlinear_time_history/buckling_braces.py.md) · [check over all records](../../source/components/nonlinear_time_history/record_demands.py.md)
