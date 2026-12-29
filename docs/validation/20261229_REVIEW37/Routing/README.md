# 1,175 mm receiver end geometry

The same 72 changed end sections and 136 projected pairs were checked against all seven Trial F cage and Preview50 geometry receipts. Coordinates are millimetres. Five Ø40 bars in each face lie symmetrically at 0, ±inner and ±outer around the section centre. Three Ø20 side rows at ±side offset are staggered. Depths are measured down from a common top surface. The nominal section is 1,175 mm square with 25 mm cover to Ø16 links. The bars have at least 41 mm clearance to the concrete face and 40 mm within-section bar clearance.

## Projection results

Lateral and side-row adjustments alone leave four negative top-flush crossing gaps. Raising eight Ø40 bottom layers by 55 mm removes these overlaps. At nodes 1304, 1305, 1337 and 1338 the bottom depths change from 1,114 to 1,059 mm on four Y beams and from 1,049 to 994 mm on four X beams. All 64 transverse-pair projections then have at least 25 mm clear gap. The 72 column projections have 38 mm for the 56 A-cage ends and 17 mm for 16 B-cage ends. The B side bars at 531 mm lie midway between projected Ø36 column bars at 486 and 576 mm. In the tested 510–536 mm side-offset band the 17 mm gap is the largest available. The 25 mm comparison remains unresolved on these ends. Aligning beam centrelines instead leaves 36 negative crossing gaps.

The bounded search preserves the main bar lateral centroids. It chooses five symmetric horizontal positions on a 1 mm grid with 40 mm clearance to column bars, considers side offsets in the stated band, and tries inward bottom shifts up to 100 mm in 1 mm steps. Side rows move within 100 mm of their nominal positions on a 2.5 mm grid. The adjacent vertical row pitch is limited to 300 mm. The end-by-end search uses a fixed order and does not prove global optimality. The 25 mm crossing target is a geometry diagnostic. Projections stop at the node centre. They omit continuation and bends between zones, the opposite parallel beam, upper-column transitions, tie bends, bar support, longitudinal torsion reinforcement at corners, aggregate size, construction tolerances and anchorage. The B cage main bars are set well inside the outer links. Their actual force paths and confinement require detailing.

Use Routes.csv for coordinates and Pairs.csv for gaps. The hold_main column retains original main depths with the new side geometry. Verify strength separately because bottom and side-row levels change. No model edits, new actions, queue or analysis are involved. Run from the repository with the original outputs tree, a fresh destination, NumPy and psutil.

```
python -B ../outputs/Study37/Routing/route.py ../outputs ../outputs/Study37/RoutingReproduction
```
