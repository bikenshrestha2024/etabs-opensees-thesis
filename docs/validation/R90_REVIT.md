# R90 · wall plate coordination in Revit 2027

**Current sizes** · For the common sizes with 84 × 15 mm ribs use [one complete file per layout](../source/components/ui/common_revit.py.md). The files below belong to the older study with 90 × 14 mm ribs.

**[P28 moving beam study](P28_MOVE.md)** · Open **P28 · Whole building → CHS results, R84 & Revit**. Use Selected.ifc for the 13/25 run or Hook_option.ifc for the longer proposed anchor extensions. Never overlay both for quantities. Sweep.ifc and Level13.ifc are separate options. Link only one CHS35_M* file and hide the corresponding host members. The isolated K220_research_sample.ifc includes the plate and keys at one level 8 panel. Hide that host plate during coordination. No native clash resolution is implied.

**P28 detailing layers** · Open **P28 · Whole building → Sizes & confinement → Revit coordination**. The common Stub_trials.ifc shows 550 proposed extensions at reference beam depth. Edge_paths.ifc shows the wall perimeter paths. Link only the CHS35 layer matching the selected layout. M0 and M2 have no steel legs. Keep coordination layers out of quantity totals. See [geometry and capacity limitations](P28_DETAIL.md).

**Joint alternatives** · In **P28 · Whole building → Ribs & connectors → Revit**, use [one frame and one brace alternative](../source/components/ui/p28_joint_ifc.py.md) with the common P28 plates. The adjusted Face150 model avoids the screened contacts by shortening the steel path. Development remains open. The [sparse stud model](../source/components/nbc105/p28_transfer.py.md) replaces the dense layer and loses opposite-face restraint. Keep each coordination view separate.

For the [28 mm whole-building study](P28_LINEAR.md), choose **P28 · Whole building → Member and interaction results**. In Revit link the host for one layout, its common plate layer, [P28_Cages.ifc](../source/components/ui/p28_anchorage.py.md) and [Studs.ifc](../source/components/nbc105/p28_connectors.py.md) once each at the same origin. The latter two layers are proposed coordination geometry. The candidate connectors exceed the upper transfer screen. Keep the older embedded boundary flanges out of this overlay.

## Choose one wall system

| Saved model | Revit exchange | Where to open |
|---|---|---|
| Common480_SHS350x16_R90x14_P28 | [One centred 28 mm plate, 286 mm RC either side](../source/components/ui/r90_plated_ifc.py.md) | **Plate 28 mm · Revit** in Direct OpenSeesPy or either Studio. Link P28_Plates.ifc and one P28 layout. |
| Common480_SHS350x16_R90x14 with Boundary25 mass trial | [25 mm clear webs and embedded boundaries](P25_BOUNDARY.md) | **Plate & ribs · C-H6.2 · Revit** under the explicit beam workflow. For the [revised cage](../source/components/ui/p25_rise_ifc.py.md) link Rise.ifc once, with the previous cage hidden. |

To reproduce the first exchange, run `python -m components.ui.r90_plated_ifc "../outputs/Common480_SHS350x16_R90x14_P28"`. The receiving project must use the same coordinates. The branch with 28 mm plates has its own evidence. Do not reuse P25 steel boundaries, stud schedules or acceptance results for it. Both exchanges remain geometry for review. Native Revit project import and built-in interference checks require confirmation in Revit.

## P25 variants

[Separate boundary and rib layers for Revit](../source/components/ui/p25_boundary_ifc.py.md) · [Engineering scope](P25_BOUNDARY.md)

[Structural checks, connector interaction and evidence limits](P25_H6.md) · [Two-leaf roof geometry](../source/components/nbc105/p25_roof.py.md)

This is a local IFC2x3 geometry exchange for the 25 mm centre plate option. The geometry comes from the seven hash-checked Common480 R90 layouts and their reviewed FVD pins. It is independent of whether any load case converged. The coordination file contains no analysis results.

## Use the link

1. Open `REPORTS/ALL_LAYOUTS/Revit25/index.html` in the common study. Select the appropriate layout. Keep each alternative in a separate view or Revit file. The layouts share coordinates and overlap if displayed simultaneously.
2. In a metric Revit project choose **Insert → Link IFC** and select `R90_M6_P25.ifc` or its equivalent. Use **Auto – IFC Origin to Internal Origin** for this local study. For the two-leaf candidate repeat with `R90_BridgeBars_P25.ifc` and `R90_BridgeStuds_P25.ifc`. Hide the concrete in the section view to inspect the steel. Check that the floor-to-floor height is 3.8 m and the roof elevation is 95 m. Local X spans −6 to 30 m. The origin has no survey transformation.
3. Create section boxes at the core and outrigger levels. Use the tag, product name or IFC GlobalId to cross-reference the layout's `_objects.csv`. In the IFC the tag `F` precedes the source frame number. `W` and `P` identify a pier and its centre plate. `CB` identifies a coupling beam by its source opening header. `S` identifies a slab object. The CSV maps merged objects back to individual source IDs.
4. Review each `_coordination.csv` by level and tag. Resolve each junction detail with the structural engineer. Check seating, edge distances, local stiffeners, bar trajectories, plate splices and component clearances against dimensioned connection and equipment drawings. Track decisions by layout, level, both tags and issue type. The `_supports.csv` lists the 32 physical support coordinates. No assumed foundation solids are included.
5. If the common geometry changes, regenerate from the matching model, reload the link, and repeat the checks. `Manifest.csv` records input and IFC hashes. Do not open an older layout's drawing as evidence for a new analysis.

Autodesk describes using IFC for a reference workflow and the limitations of native conversion. [Autodesk Revit 2027, Using IFC Files](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-Model/files/GUID-C61C2E42-0561-48C9-8459-3EAC10EC8E16.htm). Follow the import settings and linking procedure in [Autodesk Revit 2027, Link an IFC File](https://help.autodesk.com/view/RVT/2027/ENU//?guid=GUID-DE8B322A-A507-4E03-93EC-AA21F354E43B).

## Geometry basis and limits

The 25 storeys each have 30 physical frame beams, 18 columns, 14 slab objects, 4 coupling beams and 9 piers. A 600 mm composite wall is displayed as two 287.5 mm concrete zones and one 25 mm plate. The nominal centre plate volume is 80.75 m³ using the analytical lengths. Nominal intersecting wall lines share space at corners. The model retains centreline lengths so the junctions are visible for coordination. Deduct or trim intersections only after detailing. Do not take fabrication quantities from this file.

Each 2 m opening has one 600 × 1500 mm coupling beam. Its two analytical halves, centre joint, transfer arms and original mesh panels are represented by that one physical beam. Floor slabs and frame beams are shown with tops at the floor elevation as a visualization assumption. Piers and columns are continuous to that elevation. Typical monolithic joints overlap. The export does not apply analytical fixities, end offsets or mass changes.

Steel braces use the 350 × 350 × 16 mm square tube with four external 90 × 14 mm ribs at face centres. The source of the rib orientation and area is [rib_section](../../components/nonlinear_time_history/buckling_braces.py). Each device replaces the entire steel host with the two pin positions of the retained FVD review. The orange 80 mm square axis is a symbolic location marker. Its size is arbitrary and cannot bound a damper or its travel. The base IFC excludes BRBs, reinforcement, studs, welds, gussets and equipment envelopes.

| Layout | Ribbed steel | FVD | Physical objects including plates |
|---|---:|---:|---:|
| M0 | 0 | 0 | 2,100 |
| M1 | 20 | 0 | 2,120 |
| M2 | 0 | 20 | 2,120 |
| M3 | 56 | 0 | 2,156 |
| M4 | 36 | 20 | 2,156 |
| M5 | 112 | 0 | 2,212 |
| M6 | 72 | 40 | 2,212 |

## Connector and roof coordination

The exporter checks the nominal core geometry for all 175 storeys across M0–M6 before sharing five additional links. Use the same origin as the base IFC. The overlays are visual proxies. Revit's native reinforcement and connection families require separate detailing. Activate only one matching bar and stud pair per view.

| File in the local Revit25 folder | Contents | Review use |
|---|---|---|
| `R90_BridgeBars_P25.ifc` | Two-leaf candidate, 360 straight bar segments | Use with BridgeStuds |
| `R90_BridgeStuds_P25.ifc` | Two-leaf grid, 108,832 studs | Use with BridgeBars |
| `R90_Studs_P25.ifc` | Nominal D19 grid, 108,800 studs | Compare with the bar layer |
| `R90_RoofTrial_P25.ifc` | Same count, 632 vertical shifts at the roof | Replace or hide the nominal layer before displaying |
| `R90_RoofBars_P25.ifc` | 328 straight segments at four roof openings | Inspect D32 diagonal groups, trim, jambs and selected boundary bars |

The [candidate stud grid](../source/components/model/p25_connector_grid.py.md) places headed studs on both faces of each central plate. Each face has its own IFC GlobalId. The conservative nominal head envelopes leave 28 mm at perpendicular stud crossings, 96.5 mm to other plates, and 109 mm to the opening envelopes. The nominal gap between the stud tip and the outside of the 600 mm wall is 107.5 mm. These are geometric separations. They do not establish the edge distances for a concrete breakout calculation.

**Two-leaf roof trial.** The original grid flagged 528 possible contacts with the 360 straight bar segments. The separate bridge grid removes these contacts in the screen. The minimum bounds are 5.01 mm between studs and bars, 40.5 mm between bars and plates and 96.5 mm between studs and other plates. At each opening, two columns of studs on each face of both jambs receive one extra stud. This adds 32 studs per layout. See `Bridge_coordination.csv` for all 18 roof faces and `Bridge_studs.csv` for the 2,080 X-wall roof positions. The tie path between the two leaves remains unresolved. No links or holes through the steel have been assumed. There is no fabrication clearance from this result.

**Earlier single-leaf comparison.** The nominal grid identified 344 studs with potential contact and another 48 with less than the 5 mm review allowance per layout. The shifted option clears the represented bar axes by at least 5 mm. Maximum shift was 85 mm. The resulting vertical pitch ranges from 192.5 to 250 mm. Opposite faces may have different elevations. One cannot assume paired ties at the relocated positions. A clearance check does not resolve the width of a confined diagonal group.

The calculation uses straight bar segments with radii, comparing separate stud stems and heads with rounded bounding volumes and axial bounds. A nonpositive bound flags possible contact. A conservative spatial filter excludes distant axes. In `Roof_stud_moves.csv` values above the 5 mm investigation threshold are capped at 5 mm. The 5 mm allowance is a geometric research screen. It is insufficient for declaring the detail buildable. The study omits the D16 confining link paths, remaining wall reinforcement, slab bars, field tolerances, weld collars, tools and installation sequence. Lower storeys need their own bar trajectories. Check plate edges, expected load transfer, boundary elements, local buckling restraint and anchorage separately. The connector solids do not alter the perfect-bond model or add weight to an analysis.

Use the local elevation selector to inspect each wall and face. Red marks a stud with possible contact and orange identifies a relocated stud. The drawing projects several depth planes together. Use actual three-dimensional positions for a clash decision.

## Verification scope

The initial seven exports each identified 150 nominal plate intersections, four corner and two T joints at every storey. These are detailing tasks. No positive-volume intrusion into a coupling-beam opening envelope was found with the represented geometry. The screen uses same-storey, axis-aligned bounding boxes with a 1 μm numerical tolerance. It cannot verify rebar congestion, plate load transfer, excluded equipment or general building clashes. No full Revit interference check has been performed.

The STEP writer checks missing entity references, object counts, uniqueness, nominal plate volume, header geometry, continuous frame segmentation and support locations. The twelve generated files were additionally checked for IFC entity field counts, missing mandatory fields and repeated GlobalIds using the local Revit 2027 IFC2X3_TC1.xsd attribute lists, with the STEP derived SI-unit attribute handled separately. A separate STEP readback verified the locations, orientations, head and stem dimensions of 326,432 studs across the three alternatives against their respective schedules. This is a limited structural check of the exchange data. Native Revit linking and display remain unverified.

See [module and regeneration instructions](../source/components/ui/r90_revit.py.md) and [engineering scope of the wall-plate comparison](R90_PLATE_REVIEW.md).
