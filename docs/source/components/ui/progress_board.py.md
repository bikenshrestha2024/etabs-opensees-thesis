# 3D sizes and progress

[Code](../../../../components/ui/progress_board.py) · [Page](../../../../components/ui/progress_board.html) · [Tests](../../tests/test_progress_board.py.md) · [Work list](../../../../engineering/registry/WORK_BOARD.csv)

One page shows the building of M0 to M6 in 3D, the size of every member, how much of its strength is used, how far each check and earthquake run is, and who does what.

## Open it

- Main GUI and Module 37: the button **3D sizes and progress** beside the chosen study.
- Both OpenSees Studios: the same button in the *Direct OpenSeesPy* panel, or in the toolbar of the read-only view.
- Command line, with the project's conda Python:

```
python -m components.ui.progress_board <folder with M0 to M6>
python -m components.ui.progress_board <folder with M0 to M6> --save
python -m components.ui.progress_board <folder with M0 to M6> --revit
```

The first command opens the live page. It refreshes every 20 seconds and ends 30 minutes after the last window was closed. `--save` writes `PROGRESS_3D/Progress_3D.html` in the study, which opens without Python. `--revit` writes two IFC files for each layout in `PROGRESS_3D/Revit`. Other studies beside the chosen one can be picked in the list at the top.

## What the page reads

| Part of the page | Source |
|---|---|
| 3D building and sizes | the saved model of each layout, through the same code as the Revit export |
| Highest use, bars and forces | newest `Reinforcement_Design.json` of exactly this model |
| Gravity, ESM and MRSM | `Status.json` of the newest run that holds this check, with the ULS period and base shear of each layout |
| Elastic earthquake | newest member check of the linear time history |
| Short earthquake trials | newest nonlinear run of each layout and earthquake. The number is the brace shortening over its limit (ANSI/AISC 342-22 Table C3.4, pp. 38-39) |
| Brace ends, plate welds and studs | [`brace_end`](../nbc105/brace_end.py.md), only for round braces |
| Who does what | `engineering/registry/WORK_BOARD.csv` |

While the setup check in `components/nbc105/slab550_setup.py` is on hold, the current building keeps its results and the page adds that the review by Codex is still open. Results of older studies are then shown as archived.

Results of an older model never count. A stage without a result of the present model shows *Waiting*.

The page only reads. It starts no analysis and changes no model. It answers only this computer.

## Colours

*Part and size* uses the colours of the Revit export. *Highest use* goes from light to dark blue up to the limit of 1.00. Red is only used above the limit. Grey means that the member has not been checked yet.

## Revit

`M1_Parts.ifc` has the colours of the parts and `M1_Use.ifc` the colours of the highest use. In Revit choose **Insert → Link IFC**. Every member carries a property group *Thesis check* with its size, storey, highest use and bars or force. The files stay on this computer and are not published.

## Work list

Claude and Codex both keep `WORK_BOARD.csv`. Columns: `order`, `task`, `who` (Claude, Codex, You, Supervisor), `state` (DONE, DOING, NEXT, WAITING) and `note`. Change the row when a task starts or ends.

## Current floor schedule

The current Cases folder takes precedence within a study workspace. Each wall follows the actual storey elevations. The P28 connection detail is withheld for P36.
