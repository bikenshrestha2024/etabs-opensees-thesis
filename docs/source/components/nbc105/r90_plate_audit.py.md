# r90_plate_audit.py

Reads finished nonlinear trials with steel plates and shows how the wall shear divides between the concrete wall and the plate. It starts no solver and never reads a running trial. [Results](../../../validation/R90_PLATE_REVIEW.md).

| Function | What it does |
|---|---|
| `split(history, index, duration)` | Subtracts the plate shear from the total shear at the same section and the same instant. |
| `check(z, model, designs)` | Compares model, bar design, plate thickness and the saved peaks of one trial, then gives the stresses of each pier. |
| `audit(case)` | Does this for all finished trials of one layout. |

```
python -m components.nbc105.r90_plate_audit <layout folder>
```

The rest after the subtraction contains the links between the wall and the coupling beams. It is not a measured concrete stress. The pass or fail of the wall shear stays with [ACI 318-25](../nonlinear_time_history/aci_wall_shear.py.md).
