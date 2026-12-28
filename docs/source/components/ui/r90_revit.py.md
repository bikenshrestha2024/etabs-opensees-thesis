# Revit coordination export

For [CHS457](chs457_export.py.md) the same writer emits a hollow circular profile for each active steel leg. Its enclosing box is conservative for the opening check. Device axes remain schematic.

[Python source](../../../../components/ui/r90_revit.py) · [Tests](../../../../tests/test_r90_revit.py) · [Geometry basis, checks and Autodesk references](../../../validation/R90_REVIT.md)

Run from the repository using the project's Python 3.12 Conda environment.

```powershell
python -m components.ui.r90_revit "PATH_TO_COMMON480_SHS350x16_R90x14"
```

The argument is the retained study containing M0 through M6. The module uses `load_case`, `selection` and the saved damper review to reject stale geometry. It operates read-only on the analysis sources. `members` consolidates frame segments, merges contiguous wall objects and uses the shared coupling beam plan to suppress duplicate headers. `conflicts` lists plate junctions and opening envelope intrusions. `generate` writes or replaces its named IFC, CSV and HTML files in `REPORTS/ALL_LAYOUTS/Revit25`. Close dependent viewers or linked caches before regenerating.

The exporter uses metre coordinates and nominal physical dimensions, and never starts Revit or OpenSees. IFC GlobalIds derive from the layout and source key. Results or member forces must be read from the appropriate analysis run. A future geometry variant requires its own reviewed source identities.

`members` also takes the layout row, wall plate and ribs of another reviewed study. [common_revit](common_revit.py.md) uses this for the common sizes.

## Connector and roof layers

The optional layers use the [shared grid](../model/p25_connector_grid.py.md) and the bar axes from [the roof study](../../../../components/nbc105/p25_roof.py). The IFC writer converts mm to m once at the geometry boundary. It uses a repeated swept-solid representation per grid variant and a separate product for each face. To identify a stud, use plate tag, face, column and row. Columns and rows are numbered from one.

1. `core_signature` checks the repeated wall, plate and header dimensions and locations at 0.001 mm precision on every floor and across every layout. `connector_clearances` then compares the repeated storey geometry using conservative axis-aligned head envelopes.
2. `roof_studs` tests the roof bar axes against stud stem and head envelopes separately. `move_rows` tries vertical shifts in 2.5 mm steps up to 100 mm each way, minimizing total absolute vertical movement independently for each column. The search keeps the original plan positions, protects crossing stud columns, preserves the first and last row edge margins and enforces 125–250 mm vertical pitch including the transition from storey 24.
3. `connector_overlay` generates the nominal layer and the optional coordinated trial. `roof_overlay` writes the represented roof bars. `roof_view` embeds the per-face elevation in the local index without external libraries. `Manifest.csv` lists hashes for each file used in the comparison.

The shifted layer is withheld when a roof shift remains unresolved. Only use the files linked in a successful current export. The entry point expects the retained P25 geometry. A changed schedule requires regenerating the overlays and checking stability and anchorage again.

The two-leaf variant uses `bridge_check` on all 18 roof faces, with a separate bar set from `bridge_paths`. It checks the proposed studs against all 360 straight bar axes, other plates against the stud envelopes and plate solids against conservative bar bounding boxes. It writes `Bridge_studs.csv` in local millimetres for the X roof faces and `Bridge_coordination.csv` for the roof screens. The files do not alter `Roof_stud_moves.csv` or the earlier one-leaf trial. The common index defaults to the two-leaf option.

The geometry writer accepts a uniform storey height for level attribution, plate measurements, opening checks and IFC placements. The common section export uses 4 m. R90 archives retain 3.8 m.

## Current floor schedule

The plan and 3D view share a sequence of 25 positive storey heights in metres. Scalar heights are retained for historical models.
