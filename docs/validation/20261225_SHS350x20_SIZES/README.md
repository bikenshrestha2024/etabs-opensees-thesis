# Common sizes with SHS 350 × 350 × 20 braces, M0 to M6

25 December 2026 · NBC 105:2025 · research output, not a design approval

> **Newer sizes:** the steel braces are now [SHS 350 × 350 × 16 with ribs](../20261225_SHS350x16_R90x14_SIZES/README.md). All other sizes and bars of this page stay.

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

This limit was replaced on 26 December by ANSI/AISC 342-22 Table C3.4, printed pp. 38–39. See [how far a brace may deform](../../source/components/nonlinear_time_history/buckling_braces.py.md#how-far-a-brace-may-deform).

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

A storey is soft below 0.70 of the stiffness of the storey above, or below 0.80 of the mean of the three above (§5.4.1.2, printed p. 33). **M3 is at the limit: storey 12 in X has 0.6996 of the stiffness of storey 13, so by the letter of the rule it is a soft storey. M5 is just above with 0.7009.** All other layouts have room. The ratios use the design loads of the static method (§6.3, printed p. 39). With a straight-line load shape M3 gives 0.7005, so the result depends on the load shape.

What this means:

- A soft storey makes the building irregular (§5.4, printed p. 32). The static method alone is then not allowed at ULS (§3.2.1, printed p. 17). It is not allowed for this height anyway.
- The response spectrum method may be used for all types of structures (§3.2.2, printed p. 17). The design uses it, so no member check changes.
- With the old SHS 400 × 400 × 16 braces M3 had 0.713 and M5 0.714. The thicker tube makes storey 13 slightly stiffer. M1 needs this tube, so it stays in all layouts.
- The model takes the tube with sharp corners. A rolled tube has rounded corners and about 1.6% less steel by our estimate, which would bring M3 to about 0.703. Check this with the section table of the supplier.
- Do not make the braces of storey 13 stiffer without checking this again.

| Layout | Direction | To the storey above, limit 0.70 | To the mean of three above, limit 0.80 |
|---|---|---|---|
| M0 | X | 1.039, storey 12 | 1.080, storey 12 |
| M0 | Y | 1.038, storey 13 | 1.077, storey 12 |
| M1 | X | 0.876, storey 12 | 0.944, storey 11 |
| M1 | Y | 0.889, storey 12 | 0.940, storey 10 |
| M2 | X | 1.040, storey 12 | 1.081, storey 12 |
| M2 | Y | 1.038, storey 13 | 1.078, storey 12 |
| M3 | X | 0.700, storey 12 | 0.813, storey 11 |
| M3 | Y | 0.829, storey 12 | 0.896, storey 10 |
| M4 | X | 0.808, storey 12 | 0.908, storey 11 |
| M4 | Y | 0.940, storey 12 | 1.006, storey 11 |
| M5 | X | 0.701, storey 12 | 0.809, storey 11 |
| M5 | Y | 0.827, storey 12 | 0.893, storey 10 |
| M6 | X | 0.809, storey 12 | 0.906, storey 11 |
| M6 | Y | 0.940, storey 12 | 1.004, storey 11 |

## Same sections for Codex and Claude

Codex worked on the older set with SHS 400 × 400 × 16 braces until 25 December. The older braces were 3 to 5% over their buckling strength in M3, M4 and M5. Columns, beams, walls, slab and concrete were already equal. Everyone now uses the set of this page. The seven model files in [Codex's section register](../../../REPORTS/STUDIES/Size480_Clearance/Sections.csv) have the same SHA-256 as the files of the 56 nonlinear trials. The [list of common sections](../../source/components/model/common_sections.py.md) is checked by the GUI, both Studios, the headless tools and every nonlinear run.

The separate frame, beam and bar cage checks were repeated on this set. The first three columns show demand over strength: with the bars saved in the models, with one common beam schedule for all seven layouts, and with that schedule when the frames stand alone. Their limit is 1.00.

| Layout | Saved bars, frames alone with 25% | Common beam bars, all cases | Common beam bars, frames alone with P-Delta | Columns over beams, more than 1.2 | Beams, columns, joints, walls over | Bars that clash |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 0.95 | 0.98 | 0.97 | 1.22 | 0 | 0 |
| M1 | 0.95 | 0.93 | 0.97 | 1.65 | 0 | 0 |
| M2 | 0.95 | 0.98 | 0.97 | 1.22 | 0 | 0 |
| M3 | 0.95 | 0.94 | 0.97 | 1.73 | 0 | 0 |
| M4 | 0.95 | 0.97 | 0.97 | 1.58 | 0 | 0 |
| M5 | 0.95 | 0.94 | 0.98 | 1.89 | 0 | 0 |
| M6 | 0.96 | 0.97 | 0.97 | 1.65 | 0 | 0 |

The common beam schedule adds a 2% reserve. At four joints of M0 and M2 the extra bar made the beams too strong for the column rule of NBC 105:2025 Annex A §4.4.4, printed p. 74, so these beams now take the bars that the force needs.

The later [clearance study of Codex](../../../REPORTS/STUDIES/Size480_Clearance/README.md) spreads the bars of the columns further apart and lists its own open points: hooks at the outer columns, foundation uplift and a harder brace transfer check with the spectrum method alone.

[Table with all values](Frame_and_Cage_Checks.csv)

## Dampers

One damper size passes in M2, M4 and M6 under the eight full earthquakes with elastic members: Cd 5,200 kN(s/m)^0.4. It uses 0.94, 0.91 and 0.90 of the assumed 3,000 kN and at most 0.39 of the assumed 125 mm. M0, M1, M3 and M5 have no dampers. [Review note with steps, sources and comments](../../../REVIEW_MAIN/09_ENGINEERING_QA/07_DAMPER_SIZING/README.md).

## Nonlinear trials

The short trials of all eight earthquake pairs on all seven layouts run with these sizes and bars since 25 December. The mean of the eight pairs decides (§9.3.3, printed p. 47). Their results come here when all 56 are finished. Until then these sizes are final for the static and the spectrum design only.

**First five finished trials, 25 December 2026, 12:30.** M1 with Loma Prieta, M3 and M4 with Loma Prieta and Northridge. Use is demand over limit. One or two records cannot decide a size.

| Check | M1, Loma Prieta | M3, largest | M3, mean of 2 | M4, largest | M4, mean of 2 |
|---|---:|---:|---:|---:|---:|
| Storey drift, §5.5.3, p. 37 | 0.32 | 0.43 | 0.38 | 0.38 | 0.34 |
| Shear in columns | 0.84 | 0.89 | 0.83 | 0.80 | 0.79 |
| Shear in beams | 0.81 | 0.93 | 0.86 | **1.08** | 0.88 |
| Hinges of the coupling beams | 0.11 | 0.13 | 0.12 | 0.12 | 0.12 |
| Horizontal steel of the piers | 0.99 | 0.98 | 0.97 | 0.98 | 0.98 |
| Strain of the horizontal wall bars | 0.82 | **1.02** | 1.00 | **1.02** | 0.94 |
| Strain of the diagonal wall concrete | **1.08** | **1.02** | 0.90 | **1.09** | 0.91 |
| Shortening of the braces after buckling | **1.13** | 0.91 | 0.75 | 0.68 | 0.46 |
| Damper force | – | – | – | 0.79 | 0.79 |
| Damper stroke | – | – | – | 0.33 | 0.32 |
| Shear stress of the whole wall, extra screen | **1.73** | **1.97** | **1.97** | **2.03** | **1.83** |

The new wall bars and the new tube work: with the old sizes the pier steel reached 1.26 and the braces of M3 reached 1.83. Some values are above their limit in a single record: the braces of M1, the beam shear of M4 and two strains of the walls. The mean of the eight decides (§9.3.3, printed p. 47).

**Open point.** In these trials the shear stress of whole walls is about twice the largest stress of the linear design, 0.62√fck (Annex A §5.2, printed p. 77). The static and the spectrum design meet that limit. NBC 105:2025 §9.3.3.2, printed p. 48, judges a nonlinear run by the deformation of the members, so this check is an extra screen here. The supervisor has to confirm this reading, because more bars cannot lower this stress.

## Files

| File | Content |
|---|---|
| [Linear_Results_M0-M6.csv](Linear_Results_M0-M6.csv) | Use, drift, base shear and beam steel |
| [Storey_Stiffness.csv](Storey_Stiffness.csv) | Lowest stiffness ratios with the design loads and with a straight-line load |
| [Sizing_Schedule.xlsx](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261225_SHS350x20/Sizing_Schedule.xlsx) and [Word report](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261225_SHS350x20/Sizing_Schedule.docx) | Sizes, bars, forces, combinations, drift and dampers of every layout |
| [FVD_Sizing.xlsx](../../../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/FVD_Sizing.xlsx) and [Word report](../../../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/FVD_Sizing.docx) | Damper size, every tested size and earthquake, all seven layouts and the state of the 56 trials |

Reference: Federal Emergency Management Agency (2000), *Prestandard and Commentary for the Seismic Rehabilitation of Buildings*, FEMA 356, Table 5-7, p. 5-44, <https://www.nehrp.gov/pdf/fema356.pdf>.

Code: [bar design](../../source/components/nbc105/reinforcement_design.py.md) · [frames alone](../../source/components/nbc105/frame_quarter.py.md) · [brace limits](../../source/components/nonlinear_time_history/buckling_braces.py.md) · [check over all records](../../source/components/nonlinear_time_history/record_demands.py.md)
