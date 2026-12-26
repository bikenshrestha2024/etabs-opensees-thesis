# Shared grid for P25 stud trials

[Source](../../../../components/model/p25_connector_grid.py) · [Regression tests](../../../../tests/test_r90_revit.py) · [Revit workflow](../../../validation/R90_REVIT.md)

The [H6 study](../../../../components/nbc105/p25_h6.py) and [IFC exporter](../../../../components/ui/r90_revit.py) use this geometry in millimetres. The functions are pure and do not change the OpenSees model, steel–concrete bond, mass or recorded forces.

## Geometry

The study uses a proposed 19 mm headed stud on each plate face, 180 mm overall from plate face including a 32 mm diameter head, 10 mm thick. The seismic anchor requirements are in [ANSI/AISC 341-22 §D2.8](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=89). The dimensions, grid, stagger and candidate moves are study assumptions. Dimensions and available grades require supplier verification. The H6 study addresses the separate strength and stability calculations.

`stud_grid(width_mm, height_mm=3800)` returns the horizontal centre coordinates and elevation list. The horizontal axis is positive X on the 2 m and 4 m segments, positive Y on the 6 m walls. The origin is the lower-coordinate endpoint at the base of the storey. Every face has 16 rows at 237.5 mm centres. The first row on X is 88.75 mm above the base, and on Y it is 148.75 mm. Adjacent plates maintain this staggering over all 25 storeys.

| Pier length | Columns per face | Studs per face | Both faces on all such piers per storey |
|---|---:|---:|---:|
| 2 m | 8 | 128 | 1,024 |
| 4 m | 16 | 256 | 1,024 |
| 6 m | 24 | 384 | 2,304 |

## Roof exception

`roof_grid("P25-X6-6", "-Y", changes)` returns all 128 coordinate pairs for that particular face. Read `changes` with `list(csv.DictReader(stream))` from `Roof_stud_moves.csv` using UTF-8 with BOM detection. An empty list returns the nominal grid. Check the file hash against the local export manifest when reproducing a trial. The consumer must verify the complete schedule and intended selection. The helper validates matching rows, coordinate identity and vertical spacing. It cannot authenticate a partial list.

The shifted option keeps the stud count and horizontal stations. The two faces can differ in elevation. Treat each face independently for restraint checks. The search only considers represented bar segments. See [review limits](../../../validation/R90_REVIT.md) before interpreting the 5 mm screen.

## Two-leaf alternative

`bridge_grid(plate)` returns the same local coordinates on either face of each roof X pier. Distances into each jamb are 185, 425, 660, 875, 1,125, 1,375, 1,625 and 1,875 mm. The first three stations approach the projected crossings of the two opposing sets of 64 mm diagonal rows at 7.75°. The end opposite the opening retains the original 125 mm edge offset and the crossing-column stagger. The 4 m pier mirrors the layout about its midpoint. The columns at 875 and 1,125 mm use 17 rows. Other columns use 16. A discrete search at 2.5 mm elevation increments produced the explicit schedule. This option leaves the other 24 levels and all Y plates on their nominal grid.

The exporter verifies these trial stations against the axes returned by `bridge_paths` and withholds the bridge layers on contact or a stud-to-bar bound below 5 mm. The two-leaf and single-leaf layouts have different bars and different station counts. Do not reuse coordinates between them.

Plates above 30 mm get 18 stud rows on each storey instead of 16 (`plate_mm`). With 16 rows the studs of the 36 mm plate reach 1.03 of their limit, with 18 rows 0.92 (ANSI/AISC 341-22 §H6.6d(2), p. 9.1-127).
