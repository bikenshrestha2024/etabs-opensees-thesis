# Recorded loop of one member

[Module](../../../../components/nonlinear_time_history/member_loops.py) · [Saved histories](member_histories.py.md) · [Drawings](../ui/member_drawings.py.md) · [Tests](../../../../tests/test_member_loops.py)

`read(place, member, zone, run)` takes force and movement of one member from the saved histories of a finished run. The result has the values, the scale, the axis names and the place in the member. It returns `None` where the run saved nothing for the member.

| Member | Movement | Force |
| --- | --- | --- |
| Beam, column | Curvature of the section with the widest loop | Bending moment |
| Coupling beam | Slip at midspan | Shear |
| Steel brace, damper | Change of length | Axial force |
| Shear wall | Strain of the wall end | Concrete stress |

Moments follow the section: at the first end the sign of the element force is turned, at the second it stays. Curvature is positive with tension at the top. In the finished runs moment and curvature have the same sign in the elastic range at every beam section, which confirms the signs.
