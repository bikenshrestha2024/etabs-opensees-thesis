# Recorded loop of one member

[Module](../../../../components/nonlinear_time_history/member_loops.py) · [Saved histories](member_histories.py.md) · [Drawings](../ui/member_drawings.py.md) · [Tests](../../../../tests/test_member_loops.py)

`read(place, member, zone, run)` reads signed pairs in time order. Each result carries the source filename, sample count, local times, axis names, display scale, selected location and element tag where recorded. Missing, ambiguous, nonfinite or nonmonotonic records leave the plot unavailable. For batch checks, `_from_histories` accepts an open `SavedHistories` and the wall panel map where needed. It uses only the sampled float32 file, including for a coupling hinge.

| Member | Movement | Force |
| --- | --- | --- |
| Beam, column | End with widest sampled curvature range in 1/km, local Y for beams and Y or Z for columns | Moment on that axis at the same end, kN·m |
| Coupling beam | Hinge slip at midspan, mm | Shear, kN |
| Steel brace, damper | Extension or terminal movement, mm | Signed axial force, kN |
| Shear wall | Widest sampled vertical strain range among the first and last panels of the mapped boundary shells, % | Vertical RC panel stress, MPa |

Frame moments use the negative local end force at I and the positive local end force at J. Positive axial force indicates tension. Curvature retains the local section sign. The frame and wall histories are sampled in `Member_History.f32`. A peak between saved samples can be higher.

The RC panel stress combines concrete and reinforcement and excludes the separately modelled plate. Tension is positive. A panel average cannot establish the stress of an individual concrete fibre or reinforcing bar. See the [OpenSeesPy wall formulation](https://openseespydoc.readthedocs.io/en/latest/src/SFI_MVLEM_3D.html) and [recorder channels](../../../../components/nonlinear_time_history/member_histories.py).

The pairing uses the same hinge object in `Coupling_Beam_History.csv`, brace ID in `Brace_History.csv` or source frame in `Device_Accepted_Step_History.csv`. These files save accepted steps. Older runs missing the coupling file use the sampled history and show its count and filename. Invalid accepted-step data suppress that trace.


## Concrete cover and core

`cover_peak` selects the largest sampled compression relative to the installed unconfined cover cutoff across both ends and all segments of the requested frame or beam zone. It uses the recorded axial strain and available curvatures with the actual fibre coordinates, consistent with [material states](material_states.py.md). The element tag minus FRAME_SOLVER_TAG_BASE (100001) is the zero-based frame index. The core comparison uses the same element, end and sample, independent of the largest bending range. The routine returns the first crossing and number of samples for the governing segment. It performs no new analysis.
