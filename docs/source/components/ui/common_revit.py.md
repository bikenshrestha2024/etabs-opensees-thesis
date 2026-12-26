# Revit files with the common sizes

[Module](../../../../components/ui/common_revit.py) · [Tests](../../../../tests/test_common_revit.py) · [Common sizes](../model/common_sections.py.md) · [Geometry writer](r90_revit.py.md)

```powershell
python -m components.ui.common_revit "PATH_TO_COMMON480_SHS350x16_R84x15_P28"
```

This writes one complete IFC file for each layout M0 to M6 into `REPORTS/ALL_LAYOUTS/Revit` of the study. It only reads the saved models and starts neither Revit nor OpenSees. All seven take about 15 seconds.

## Open it in Revit

1. Press **Plate 28 mm · Revit** in the main window or in either OpenSees Studio. The page with the seven files opens.
2. In Revit choose **Insert → Link IFC** and pick one layout, such as `Common_M1.ifc`.
3. Hide the older R90, P25 and P28 links. They show other ribs or plates.

## What is in a file

| Member | Number | Size |
|---|---:|---|
| Columns | 450 | 1,100 and 1,250 mm square |
| Beams | 750 | 480 × 1,000 mm |
| Slabs | 350 | 140 mm |
| Wall piers, each with one steel plate | 225 | 600 mm with 28 mm in the middle |
| Coupling beams | 100 | 600 × 1,500 mm |
| Steel braces | 0 to 112 | SHS 350 × 350 × 16 with ribs 84 × 15 mm |
| Dampers | 0 to 40 | axis only |

`Common_Mn_members.csv` lists every member with its storey, section and model objects. `Common_Mn_supports.csv` lists the 32 supports.

## Checks

`export` stops when a layout does not have the common sizes, when the number of members differs, or when the damper review is missing. `rev.conflicts` looks for members inside door openings. `page` opens the files only for the exact saved model they were made from, and only when they were not changed since.

## Limits

The members follow the axes of the analysis model, so solids overlap at joints. Bars, studs, welds, gusset plates and damper bodies are not included. The files show the geometry of a research model and are not for fabrication. They stay on this computer, because the model is not published.
