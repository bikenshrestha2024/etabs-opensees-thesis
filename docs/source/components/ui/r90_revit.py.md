# Revit coordination export

[Python source](../../../../components/ui/r90_revit.py) · [Tests](../../../../tests/test_r90_revit.py) · [Geometry basis, checks and Autodesk references](../../../validation/R90_REVIT.md)

Run from the repository using the project's Python 3.12 Conda environment.

```powershell
python -m components.ui.r90_revit "PATH_TO_COMMON480_SHS350x16_R90x14"
```

The argument is the retained study containing M0 through M6. The module uses `load_case`, `selection` and the saved damper review to reject stale geometry. It operates read-only on the analysis sources. `members` consolidates frame segments, merges contiguous wall objects and uses the shared coupling beam plan to suppress duplicate headers. `conflicts` lists plate junctions and opening envelope intrusions. `generate` writes or replaces its named IFC, CSV and HTML files in `REPORTS/ALL_LAYOUTS/Revit25`. Close dependent viewers or linked caches before regenerating.

The exporter uses metre coordinates and nominal physical dimensions, and never starts Revit or OpenSees. IFC GlobalIds derive from the layout and source key. Results or member forces must be read from the appropriate analysis run. A future geometry variant requires its own reviewed source identities.
