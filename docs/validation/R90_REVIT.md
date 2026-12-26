# R90 · wall plate coordination in Revit 2027

This is a local IFC2x3 geometry exchange for the 25 mm centre plate option. The geometry comes from the seven hash-checked Common480 R90 layouts and their reviewed FVD pins. It is independent of whether any load case converged. The coordination file contains no analysis results.

## Use the link

1. Open `REPORTS/ALL_LAYOUTS/Revit25/index.html` in the common study. Select the appropriate layout. Keep each alternative in a separate view or Revit file. The layouts share coordinates and overlap if displayed simultaneously.
2. In a metric Revit project choose **Insert → Link IFC** and select `R90_M6_P25.ifc` or its equivalent. Keep the source origin for comparison. Check that the floor-to-floor height is 3.8 m and the roof elevation is 95 m. Local X spans −6 to 30 m. The origin has no survey transformation.
3. Create section boxes at the core and outrigger levels. Use the tag, product name or IFC GlobalId to cross-reference the layout's `_objects.csv`. In the IFC the tag `F` precedes the source frame number. `W` and `P` identify a pier and its centre plate. `CB` identifies a coupling beam by its source opening header. `S` identifies a slab object. The CSV maps merged objects back to individual source IDs.
4. Review each `_coordination.csv` by level and tag. Resolve each junction detail with the structural engineer. Check seating, edge distances, local stiffeners, bar trajectories, plate splices and component clearances against dimensioned connection and equipment drawings. Track decisions by layout, level, both tags and issue type. The `_supports.csv` lists the 32 physical support coordinates. No assumed foundation solids are included.
5. If the common geometry changes, regenerate from the matching model, reload the link, and repeat the checks. `Manifest.csv` records input and IFC hashes. Do not open an older layout's drawing as evidence for a new analysis.

Autodesk describes using IFC for a reference workflow and the limitations of native conversion. [Autodesk Revit 2027, Using IFC Files](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-Model/files/GUID-C61C2E42-0561-48C9-8459-3EAC10EC8E16.htm). Follow the import settings and linking procedure in [Autodesk Revit 2027, Link an IFC File](https://help.autodesk.com/view/RVT/2027/ENU//?guid=GUID-DE8B322A-A507-4E03-93EC-AA21F354E43B).

## Geometry basis and limits

The 25 storeys each have 30 physical frame beams, 18 columns, 14 slab objects, 4 coupling beams and 9 piers. A 600 mm composite wall is displayed as two 287.5 mm concrete zones and one 25 mm plate. The nominal centre plate volume is 80.75 m³ using the analytical lengths. Nominal intersecting wall lines share space at corners. The model retains centreline lengths so the junctions are visible for coordination. Deduct or trim intersections only after detailing. Do not take fabrication quantities from this file.

Each 2 m opening has one 600 × 1500 mm coupling beam. Its two analytical halves, centre joint, transfer arms and original mesh panels are represented by that one physical beam. Floor slabs and frame beams are shown with tops at the floor elevation as a visualization assumption. Piers and columns are continuous to that elevation. Typical monolithic joints overlap. The export does not apply analytical fixities, end offsets or mass changes.

Steel braces use the 350 × 350 × 16 mm square tube with four external 90 × 14 mm ribs at face centres. The source of the rib orientation and area is [rib_section](../../components/nonlinear_time_history/buckling_braces.py). Each device replaces the entire steel host with the two pin positions of the retained FVD review. The orange 80 mm square axis is a symbolic location marker. Its size is arbitrary and cannot bound a damper or its travel. No BRBs, rebar, welds, studs, gussets, manufacturer clearances or equipment enclosures are assumed.

| Layout | Ribbed steel | FVD | Physical objects including plates |
|---|---:|---:|---:|
| M0 | 0 | 0 | 2,100 |
| M1 | 20 | 0 | 2,120 |
| M2 | 0 | 20 | 2,120 |
| M3 | 56 | 0 | 2,156 |
| M4 | 36 | 20 | 2,156 |
| M5 | 112 | 0 | 2,212 |
| M6 | 72 | 40 | 2,212 |

## Verification scope

The initial seven exports each identified 150 nominal plate intersections, four corner and two T joints at every storey. These are detailing tasks. No positive-volume intrusion into a coupling-beam opening envelope was found with the represented geometry. The screen uses same-storey, axis-aligned bounding boxes with a 1 μm numerical tolerance. It cannot verify rebar congestion, plate load transfer, excluded equipment or general building clashes. No full Revit interference check has been performed.

The STEP writer checks missing entity references, object counts, uniqueness, nominal plate volume, header geometry, continuous frame segmentation and support locations. The seven generated files were additionally checked for IFC entity field counts, missing mandatory fields and repeated GlobalIds using the local Revit 2027 IFC2X3_TC1.xsd attribute lists, with the STEP derived SI-unit attribute handled separately. This is a limited structural check of the exchange data. Native Revit linking and display remain unverified.

See [module and regeneration instructions](../source/components/ui/r90_revit.py.md) and [engineering scope of the wall-plate comparison](R90_PLATE_REVIEW.md).
