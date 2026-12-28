# Member histories

[Source](../../../../components/nonlinear_time_history/member_histories.py) · [Recorders](full_recorders.py.md) · [Result book](result_book.py.md)

Saves the response of every beam, column, wall element, pier and coupling beam during a run, so the force history and the hysteresis loop of any member can be drawn later. The elastic tower saves its frame members and piers too.

| Members | Channels |
|---|---|
| Beams | Axial force, both shears, torsion, both moments at both ends, chord rotation, axial strain and curvature of the end sections, lengthening at the [axial release](../model/beam_axial_release.py.md) |
| Columns | Axial force, both shears, torsion, both moments and chord rotations at both ends, axial strain and curvatures of the end sections |
| Wall elements | Vertical strain and stress of the first and last panel, curvature, shear deformation |
| Piers | Axial force, shear and moment in the wall plane and out of it, and torsion of every cut, from [PierForces](wall_coupling_checks.py.md) |
| Coupling beams | Axial force, both shears, torsion, both moments and the slip at mid-span |

Runs before 24 December 2026 saved only bending moment and rotation for beams. Their other beam forces exist as peaks in the [envelope files](full_recorders.py.md), not as histories. A full record now needs about 650 MB per run for this file.

Samples are accepted steps at least 0.02 s apart. `Member_History.f32` holds one row of 32-bit numbers per sample, and `Member_History_Index.json` names the columns. The [envelope files](full_recorders.py.md) hold the peaks between two samples. Units are kN, m, rad and s.

```python
from components.nonlinear_time_history.member_histories import SavedHistories

saved = SavedHistories("<run folder>/NONLINEAR_RC/XY")
beam = saved.member("BEAM", "<ETABS name>")      # {"MY_I": ..., "theta_y_I": ...}
```

The file can be read while the run goes on. A row that was only partly written is left out. A member made of several segments appears once per segment, and `member` returns the first. The [run report](run_report.py.md) saves one member as a CSV file with all its segments. [Material states](material_states.py.md) are worked out from the section strains.

## Recorder audit and stiffness review

New nonlinear beam samples retain both bending curvatures and both chord rotations at each end for the material-state calculation. Member groups with incompatible response widths stop at setup to prevent indexing one member as another. Older single-curvature records remain readable.

## Depth650 batch

Studio uses a GitHub receipt only when the local member history is missing. The URL is confined to the study release. Studio checks the index, ZIP and extracted recorder hashes before exposing the history. A corrupt or interrupted download cannot replace a local history.

## Steel plates

With steel plates in the walls every pier has six more channels: `V_PLATE_kN`, `N_PLATE_kN`, `M_PLATE_kNm`, `V_OUT_PLATE_kN`, `M_OUT_PLATE_kNm` and `T_PLATE_kNm`. They are the parts of the pier shear, axial force, in-plane moment, shear across the wall, moment across the wall and torsion that the plate carries at the same moment. The studs, connectors and anchorage of the plate are designed from them. Runs before 27 December 2026, 23:30, hold the shear only.
