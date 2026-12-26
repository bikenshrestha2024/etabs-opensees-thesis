# P28 joint geometry and Revit coordination

[Source](../../../../components/ui/p28_joint_ifc.py) · [Regression tests](../../../../tests/test_p28_joint_ifc.py) · [Verified P28 hosts and plates](r90_plated_ifc.py.md) · [Shared IFC writer](r90_revit.py.md) · [Geometric intersection methods](p25_boundary_ifc.py.md)

The module reads the seven pinned P28 cases, verifies the source IFC exchange and proposed FVD work points, and writes separate alternatives under `REPORTS/ALL_LAYOUTS/P28_joint/IFC`. The existing model, plate, brace, spring and material inputs remain unchanged. The program runs neither a solver nor Revit.

```powershell
python -m components.ui.p28_joint_ifc "../outputs/Common480_SHS350x16_R90x14_P28"
```

## Assemble one option in Revit

Use [Link IFC](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-Model/files/GUID-DE8B322A-A507-4E03-93EC-AA21F354E43B.htm) with a common origin. The files use metre coordinates. As an example for M6,

1. Link `M6_Frame.ifc` with `../../R90_P28_IFC/P28_Plates.ifc`. The host contains 750 beams, 450 columns, 350 slabs, 100 coupling beams, 225 split RC piers and the applicable FVD axis markers. The two RC leaves are each 286 mm thick with a 28 mm space at their centre. No plate runs through a coupling beam. Keep the old `P28_M6.ifc` and P25 layers hidden.
2. Pick one geometry. `M6_Twin45_Face150.ifc` includes the SHS, eight ribs per leg and the two cheek plates per end with revised end stations. For a penetration sensitivity, replace that entire file with `M6_Twin45.ifc` plus either `M6_Twin45_P150.ifc` or `M6_Twin45_P600.ifc`. Each leg is split into non-overlapping I-end tube, ribbed region tube, J-end tube and longitudinal plate set for selection.
3. Optional reinforcement and wall anchor layers are `../../P28_linear/Anchorage/P28_Cages.ifc` and one of `../../P28_linear/Connectors/Studs.ifc` or `../Transfer/Sparse_studs.ifc`. The brace clearance screen excludes those optional items. Check reinforcement and plate anchorage interfaces separately.
4. Substitute the layout and rib key to compare options. M0 and M2 have no SHS legs, so use only their frame and wall layers. The 80 mm square device axes show position only. Manufacturer envelopes, pin movement, attachments and maintenance access need separate review.

## Geometry checks

The source inverted V has 3,000 mm run and 3,800 mm rise. The sharp-corner SHS is 350 × 350 × 16 mm. R90 and R84 carry a single 90 × 14 or 84 × 15 mm plate at each exterior face centre. Twin45 uses two 45 × 14 mm plates per face at ±80 mm from centre. Nominal area is 26,416 mm² in each ribbed section. Lengths below are analyst-selected physical space studies. They have no implied code endorsement.

- Sweep each tube and rib rectangle against axis-aligned RC and wall-plate solids. The intervals come from projections onto Cartesian axes, the brace axis and cross products of local section and global axes. Use a 0.001 mm geometric tolerance. Reject midspan obstructions. Expand each host by 25 mm along each Cartesian axis, then round the necessary I and J square setbacks up to 5 mm. Reserve the first and last 150 mm of tube for connections without ribs.
- Each cheek measures 400 mm across the in-plane transverse axis and 45 mm thick. Its centre lies 197.5 mm from the SHS axis along the out-of-plane normal on either side. P150 and P600 overlap the end zone by 150 mm and project 150 or 600 mm toward the host. Face150 retracts each end by the P150 penetration along the axis, rounded up to 1 mm. The nearest cheek can thus have an edge or point tangent or a sub-millimetre gap. Effective bearing area and an anchor force path remain unverified.
- The final solid screen checks every product against candidate host boxes and the other legs and device-axis markers. Devices against devices and intentional interfaces of one leg are excluded from the inter-leg count. Frame joins retain analytical centreline overlaps. The screen covers only the defined brace interfaces.

## Recorded results and limits

`Index.csv` identifies 67 files with hashes, source identities and counts. `Clearance.csv` lists 888 leg and variant rows with source IDs, host keys and proposed cuts. `Summary.csv` records per-layout counts and maximum individual host overlap lengths along the leg. Per rib option, P150 reaches RC at 296 beam, 256 column and 40 wall ends, up to 101.97 mm. P600 also reaches the 28 mm core plate at 40 ends and creates 16 inter-product penetrations in M1, M3 and M5 combined. Face150 removes all positive-volume intersections in these checks. Resulting tube lengths are only 1,847.487–2,371.487 mm against the 4,841.487 mm work-point spacing. The analytical pin distance, deformable steel length and these cut lengths are separate quantities.

The writer checks STEP references, product identities and extrusion counts. A separate readback verified all 67 hashes and 56,220 rectangular extrusions and compared brace/cheek volumes to the end schedule. Native Revit display and interference checking remain unverified. These shapes omit weld geometry, anchors, embed plates, gusset rotation, fabrication tolerances and cyclic deformation. No end stiffness, force capacity or post-buckling restraint follows from visual fit. Reconcile the complete force path, added steel, cuts and weights before any model revision.

## Revit 2027 schema check

The issued comparison contains 67 host and brace IFC files, a separate sparse anchor layer and the common wall plate file. A readback compared 806,514 STEP entities in these 69 files with field lists from the installed Revit 2027 IFC2X3_TC1.xsd. The check followed base types, counted the restricted SI unit type once and required the derived dimensions marker. It found no field-count mismatches, missing required fields, dangling entity references, duplicate entity numbers or repeated GlobalIds within individual files. This limited readback does not establish full IFC conformance or confirm native Revit display, interference or model approvals.
