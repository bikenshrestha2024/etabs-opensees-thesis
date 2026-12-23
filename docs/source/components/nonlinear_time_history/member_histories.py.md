# Member histories

[Source](../../../../components/nonlinear_time_history/member_histories.py) · [Recorders](full_recorders.py.md) · [Result book](result_book.py.md)

Saves the response of every beam, column, wall element and pier during a nonlinear run, so the hysteresis loop of any member can be drawn later.

| Members | Channels |
|---|---|
| Beams | Vertical bending moment and chord rotation at both ends |
| Columns | Axial force, and moment and chord rotation at both ends in both directions |
| Wall elements | Vertical strain of the first and last panel, curvature, shear deformation |
| Piers | Shear, axial force and in-plane moment of every cut, from [PierForces](wall_coupling_checks.py.md) |

Samples are accepted steps at least 0.02 s apart. `Member_History.f32` holds one row of 32-bit numbers per sample, and `Member_History_Index.json` names the columns. The [envelope files](full_recorders.py.md) hold the peaks between two samples. Units are kN, m, rad and s.

```python
from components.nonlinear_time_history.member_histories import SavedHistories

saved = SavedHistories("<run folder>/NONLINEAR_RC/XY")
beam = saved.member("BEAM", "<ETABS name>")      # {"MY_I": ..., "theta_y_I": ...}
```

The file can be read while the run goes on. A row that was only partly written is left out. A member made of several segments appears once per segment, and `member` returns the first.
