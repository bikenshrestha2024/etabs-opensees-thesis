# R90 model with 28 mm embedded plates

[Exporter](../../../../components/ui/r90_plated_ifc.py) · [Tests](../../../../tests/test_r90_plated_ifc.py) · [Plate assignment](../../../../components/nonlinear_time_history/wall_steel_plates.py) · [IFC geometry writer](r90_revit.py.md)

Run `python -m components.ui.r90_plated_ifc "../outputs/Common480_SHS350x16_R90x14_P28"`. The read-only study export writes its files under `REPORTS/ALL_LAYOUTS/R90_P28_IFC`. The GUI entry point `page(case)` takes a verified StudioCase and returns the local HTML path only for a matching model, configuration, damper review where applicable and corresponding files. Rebuilding or revising the source requires a fresh review of the pinned identities.

In Revit use [Link IFC](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-Model/files/GUID-DE8B322A-A507-4E03-93EC-AA21F354E43B.htm) at the IFC origin with `P28_Plates.ifc` and one `P28_Mn.ifc` layout. Hide the previous layout and all P25 steel, bar, stud and end-cut layers. The lightweight overlays show the plates, headers and diagonal legs. The rest of the frame and slabs are omitted.

The seven saved models each contain 3,200 plated wall shell positions. The shared IFC contains 225 plate solids, one per rectangular pier aligned with the wall midplane. `Plate_sources.csv` lists the original zero-based shell indices and IFC IDs. Each layout contains 100 coupling beams without plate steel. Its SHS braces carry four longitudinal ribs per leg. Proposed damper work points come from the saved pin review. The 80 mm square marker indicates only the damper axis. The weight surrogate is omitted from the visual geometry.

| Layout | SHS legs | Ribs | Damper axes |
|---|---:|---:|---:|
| M0 | 0 | 0 | 0 |
| M1 | 20 | 80 | 0 |
| M2 | 0 | 0 | 20 |
| M3 | 56 | 224 | 0 |
| M4 | 36 | 144 | 20 |
| M5 | 112 | 448 | 0 |
| M6 | 72 | 288 | 40 |

The IFC reflects the analytical centrelines. Finite-thickness solids can overlap at intersecting walls. Check junctions, plate continuity, anchorage, equipment envelopes and transitions separately. These overlays do not establish as-built quantities or code acceptance. They make no changes to the source cases.
