# r90_plate_static.py

Applies the same storey forces to the R90 walls without and with a steel plate, in all seven layouts, and compares the shear left in the concrete wall. The saved models stay as they are. [Results](../../../validation/R90_PLATE_REVIEW.md).

| Function | What it does |
|---|---|
| `pier(axis, line, lo, hi)` | Gives the pier of a wall panel. It stops when a panel crosses a door. |
| `overlay(ops, mm)` | Adds `ElasticMembranePlateSection` in `ShellMITC4` on the nodes of every wall panel, none on a coupling beam. |
| `trial(case)` | Solves one layout with and without the plate. |
| `sensitivity(rows)` | Compares the largest shear of each pier over both eccentricities. |
| `identity(case)` | Records the hashes of the model, its settings and its script. |
| `publish(output, identities)` | Saves the comparison only when all 3,150 cases are present. |
| `plate_page(case)` | Shows it in the GUI, but only while the hashes still agree. |

```
python -m components.nbc105.r90_plate_static <study folder>
```

The storey forces are the same in both models. The change of period, weight and base shear is part of the [wall plate design](../nonlinear_time_history/wall_steel_plates.py.md), not of this comparison.
