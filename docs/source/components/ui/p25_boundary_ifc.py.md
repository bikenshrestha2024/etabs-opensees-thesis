# Embedded boundaries and the fixed opening IFC review

[Exporter](../../../../components/ui/p25_boundary_ifc.py) · [Geometry tests](../../../../tests/test_p25_boundary_ifc.py) · [Engineering assumptions](../../../validation/P25_BOUNDARY_CLAUSES.md) · [Earlier P25 links](r90_revit.py.md)

This review uses the embedded boundary concept in [ANSI/AISC 341-22, Commentary Fig. C-H6.2, printed p. 9.1-400](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=454). The section dimensions, closure and stud arrangement are research proposals. A geometry review cannot establish composite action, weld design, connector capacity, cover or construction acceptance.

## Create and link the layers

Run this from the repository root in the project's Python environment.

```powershell
python -m components.ui.p25_boundary_ifc "../outputs/Common480_SHS350x16_R90x14"
```

The callable `generate(root)` returns the local report at `REPORTS/ALL_LAYOUTS/Boundary25/IFC/index.html` under the supplied root. The report links the IFC2x3 files, member tags, fingerprints and conflict tables. The exporter reads the saved layouts and leaves their analyses, masses and supports unchanged.

1. Follow [Autodesk's Revit 2027 Link IFC guide](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-Model/files/GUID-DE8B322A-A507-4E03-93EC-AA21F354E43B.htm). Link one host, for example `R90_Host_M6_P25.ifc`. Use the same origin for every layer. Hide all older wall and stud links. The new host restores the gross 600 mm wall envelope for coordination.
2. Link `R90_BoundarySteel_P25.ifc` and `R90_BoundaryStuds_P25.ifc` once. The shared core contains 500 vertical pieces, 867 horizontal pieces and 850 clear web panels. The two faces per panel carry 234,824 studs in total. Each 19 mm stud projects 180 mm including its 32 × 10 mm head.
3. To inspect the possible corner fill, link `R90_Closure_P25.ifc` separately. To identify the incompatible earlier roof detail, link `R90_BridgeBars_P25.ifc` temporarily and review `Roof_contacts.csv`.
4. To compare another configuration, switch the host and retain the common layers. Every layout has its own host tag and interface table. Use `Manifest.csv` to match exported files and source model hashes.

## R90 ribs and end interferences

Each host contains the complete brace solids. An IFC member has four strips forming the square tube and four non-overlapping 90 × 14 mm external ribs, centred on its faces. The SHS is 350 × 350 × 16 mm. Rib centroids lie at ±220 mm along local U or V and the tips at ±265 mm. With the unit leg vector directed from i to j, U points along global Z crossed with the leg, normalized. V points along the leg crossed with U. The [source layout](../../../../components/model/outrigger_layout.py) and [section calculation](../../../../components/nonlinear_time_history/buckling_braces.py) assume full-length ribs. The IFC check integrates each section rectangle and compares the sum with the saved model. It obtains 26,416 mm² and 522,059,045.33 mm⁴ about each axis. The analytical torsion constant remains the tube value of 596,155,264 mm⁴.

Each proposed FVD uses a single symbolic 80 mm square axis in place of the source frame. The source weight surrogate is excluded from the geometry. The exporter checks the [retained FVD assignments](../../../../components/sections/retained_fvd.py) and rejects duplicate axes.

| Layout | Steel legs | Ribs | FVD axes | Steel legs at boundaries | Individual ribs at webs |
|---|---:|---:|---:|---:|---:|
| M0 | 0 | 0 | 0 | 0 | 0 |
| M1 | 20 | 80 | 0 | 10 | 12 |
| M2 | 0 | 0 | 20 | 0 | 0 |
| M3 | 56 | 224 | 0 | 10 | 12 |
| M4 | 36 | 144 | 20 | 0 | 0 |
| M5 | 112 | 448 | 0 | 20 | 24 |
| M6 | 72 | 288 | 40 | 0 | 0 |

`Legs.csv` gives work points, host IFC IDs, properties and theoretical setback limits for each end, in mm. `Leg_components.csv` gives each swept component's centre, contact tags and first and last contact stations. The exporter translates a rectangle along the work line and intersects its admissible intervals on every separating axis. Limits can include gaps between prisms. The longest reaches from i are 584.778 mm for the tube, 698.778 mm for the ribs and 29.040 mm for the subset at web plates. The maximum for a symbolic FVD marker is 413.778 mm. No recorded steel contact occurs at j. No leg intersects a stud envelope using a 32 mm square over the stud's full projection.

For M1, M3 or M5, **replace** the host with its corresponding `R90_EndTrial_M1_P25.ifc`, `R90_EndTrial_M3_P25.ifc` or `R90_EndTrial_M5_P25.ifc` to inspect a conditional end cut. Keep the shared boundary layers visible. Only the affected steel legs have a square cut at 850 mm from i. At a 3,000 mm run and 3,800 mm rise, the 300 mm half-wall band and 265 mm tip radius give an axial extent of approximately 820 mm, using (300 × leg length + 265 × rise) / run. The choice of 850 mm provides a nominal modelling allowance only. Rechecking those legs found zero intersections with the modelled boundary steel, webs, wall solids or optional closures.

**The trial leaves a connection gap.** Check gussets, rib force transfer, welds, anchorage, effective brace length and stiffness before updating analysis or quantities. Damper marker intersections remain for pin and device coordination at 10 axes in each of M2 and M4 and 20 axes in M6. No clipped damper is proposed.

## How to read the conflict tables

The [boundary schedule](../../../../components/model/p25_boundary.py) supplies millimetre coordinates for the steel prisms. The [restraint grid](../../../../components/nbc105/p25_restraint.py) supplies the stud positions. The IFC geometry uses metres. Positive volume overlap uses a 0.001 mm tolerance. Touching faces at plate edges are expected. The check found zero overlapping steel pairs and zero intrusions into the 100 fixed openings. Stud face envelopes also cleared those openings and neighbouring steel.

The layout tables count intersecting pairs, including intentional concrete embedment. A separating axis test includes angled brace solids and ribs. Damper axes are symbolic. Check the actual gussets, pins, damper body and travel allowance separately. At the roof, the check measures the minimum distance from each finite bar axis to a steel prism and subtracts the bar radius. Rounded end envelopes are conservative. Of 360 earlier straight segments, 192 contact the new steel and 144 of those also contact the studs. The combined count is 192. The earlier detail cannot be released as drawn.

## Corner quantities per layout

The centreline wall solids have a union of 1,869.600 m³. Four outside box corners extend into 225 × 225 mm quadrants beyond the truncated rectangular hosts. Across 100 storey pieces this exposes 6.226096 m³ of modelled steel. The optional 300 × 300 mm corner closures stay inside the outer wall bands and leave 75 mm between the box face and concrete edge before reinforcement.

The gross addition is 34.200 m³ over 95 m. Deducting the exposed box steel leaves 27.973904 m³. Partitioning by the faces of the intersecting rectangular steel and concrete solids avoids counting beam and slab overlap twice and leaves **20.917600 m³** of additional concrete. See `Closure_net.csv` for each piece. This quantity excludes angled connections, ties, bars, equipment and welds. Confirm the physical corner geometry and update the structural model and load accounting separately before relying on the proposed closure.
