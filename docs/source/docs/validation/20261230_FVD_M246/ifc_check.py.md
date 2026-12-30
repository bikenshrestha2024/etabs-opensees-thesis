# M2, M4 and M6 device and section assignments

[Read the checker](../../../../../docs/validation/20261230_FVD_M246/ifc_check.py) · [Trial 1 geometry and source files](../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/README.md#trial-1-geometry-for-revit)

Use `python -B docs/validation/20261230_FVD_M246/ifc_check.py ../outputs` from the repository root to print a CSV table. Calling `check(out)` returns the same rows as dictionaries. The input directory contains the installed `OutriggerBeams/T1` study. The checker reads prepared inputs and assignments without starting a solver or writing to the study.

Each row identifies one installed leg by layout, storey, source frame, IFC GlobalId, Studio element and end nodes. Count each leg once. The layout totals repeat on each row. The number of prepared windows is a count of input records. The analysis status must come from separate completion receipts.

| Layout | CHS braces | Dampers on 13 | Dampers on 25 |
| --- | ---: | ---: | ---: |
| M2 | 0 | 20 | 0 |
| M4 | 36 | 20 | 0 |
| M6 | 72 | 20 | 20 |

The checker compares the local IFCs with the [archived files](../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/Trial1_IFC.zip). It reads the STEP solids back against the model and checks the 28 receivers on each truss level. It also matches both Studio projects to their material receipts, checks the installed devices against every available common Trial 1 preparation and verifies that a damper replaces its host. Studio uses more than one analysis element for many physical members. The checker compares wall and plate meshes by source and connectivity, with a total wall thickness of 600 mm.

The Tcl project uses millimetres. Divide the SI coefficient by 1,000 raised to the velocity exponent and the spring stiffness by 1,000 to obtain the Tcl values. OpenSeesPy uses metres. Both projects represent the same numerical law with Cd 5,200 kN/(m/s)^0.4 and K 362,478.461 kN/m. The 80 IFC damper solids show the axes only. Their drawn width is a display convention. The checks cover model coordination. They do not establish performance, a native Revit import or a damper body diameter.
