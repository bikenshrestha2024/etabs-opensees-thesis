# U800 member design and geometry

Open Views/U800/index.html in the M0-M6_U800_Roof download. It starts at level 13 of M6. Pick a shape or a table row to see the member dimensions, design notes, source IDs, IFC GlobalId and Studio tags. Select **All storeys** to search across levels, then narrow by family or identifier. Try F403 on level 13 for the beam schedule or W01-X6-10 on level 1 for a wall pier. An IFC file opens in Revit. The .osmodel and .ospj files are geometry projects for the Python and Tcl editions of OpenSees Studio.

## Design scope

The 25-storey frame has 800 × 1,000 mm beams, 1,300 mm square columns, 140 mm slabs, 600 × 1,500 mm coupling beams and M45 concrete. The reinforcement grade is Fe550. The design includes 720 kN roof live load at level 25 in full gravity. Roof live participation in seismic weight is zero.

- **Beam and column notes** show the common M0–M6 schedule. A beam zone shows outer + inner counts for each face. The inset adds to 41 mm plus half the bar diameter to locate the outside centre. Any extra gap adds to the ordinary second-row centre spacing of twice the diameter for the selected 36 and 40 mm bars. Cage D has 44 bars of 40 mm and 12 of 36 mm. The 24 projected wall crossings on levels 12, 13 and 25 still need a termination detail. Some orthogonal beam gaps at columns are as small as 3 mm.
- **Slab, coupling, wall and plate notes** give results for the selected layout. Individual pier sizing is provisional. A 600 mm wall contains a 36 mm steel plate with 282 mm concrete each side. Plate transfer, joints, welds and anchorage require review. The 150 plate junctions per layout flag shared corners and T intersections. The geometry check reported no opening-envelope intersections.
- **Braces and dampers** use inverted V geometry. Braces are circular 406.4 × 20 mm tubes. Each FVD replaces its host brace. The IFC indicates the damper axis schematically. M2 has 20 dampers and no steel braces. Device ratings and cyclic response still require confirmation.

The linked geometry models omit reinforcement, connectors, gussets, receivers, welds and analysis load cases. The viewing geometry joins the coupling-beam midpoints. Each coupling member maps to two beam halves and six transfer links. Use the verified solver assembly and schedule evidence for analysis. This viewer provides no construction release, native application certification or nonlinear response verification.

## Trace and regeneration

[Manifest.csv](Manifest.csv) records the model and file hashes for all seven layouts. The index covers 15,076 IFC objects and 128,826 Studio elements. Each layout has its own member table and 32-support coordinate table. IFC uses metres, Studio Python uses kN and m, and Studio Tcl uses kN and mm. Geometry tags identify each display element within its layout.

Use the project environment from the repository root. Keep Views beside Frame, Build and Plate. The index reads the model-matched Frame/Sources.csv, Frame/Beams.csv, Frame/Columns.csv, Build/Panels.csv, Build/Braces.csv, Build/PierSizing.csv and Plate/Headers.csv. It verifies the member crosswalk and geometry hashes before embedding the data. Run the export only when generating a fresh destination.

~~~text
python -B ../outputs/Roof800/Views/export.py ../outputs/Roof800/U800 ../outputs/Roof800/Build/Weights.csv <new-folder>
python -B ../outputs/Roof800/Views/index.py <new-folder>
~~~
