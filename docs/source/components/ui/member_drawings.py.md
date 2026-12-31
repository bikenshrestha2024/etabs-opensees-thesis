# Drawings of a member

[Module](../../../../components/ui/member_drawings.py) · [Data](../nbc105/member_details.py.md) · [Tab in the form](member_details_tab.py.md) · [Tests](../../../../tests/test_member_drawings.py)

`figure(member, layout, view, zone, loop)` draws one member. `views(family)` lists the views of its kind.

| View | Shows |
| --- | --- |
| Overview | Section, 3D bars, side view, place, stress and strain, hysteresis |
| Section, Side view, From above, 3D bars | Bars and hoops to scale. A beam has one cut between the columns and one inside the column |
| Side view and 3D view of a brace or damper | The bay to scale with its beams, columns and walls. End plates and pins are a sketch |
| Place | The member in the floor plan and its storey |
| Stress and strain | Unconfined and confined concrete, and the steel |
| Hysteresis | The calculated loop, and the recorded loop of a finished run in orange |
| Force and speed | The law of a damper |

Number and size of the bars are the ones of the model. Hoops and ties have their real thickness in a section. The legs stand at even distances. Every stirrup corner of a column holds one bar or a pair. Beam bars are straight and the stirrup is bent around them. A wall end has one hoop on each side of the steel plate and a tie at every main bar. Orange dots are small bars Ø12 that hold stirrup corners without a main bar. They are not counted. In 770 of 1,778 beam zones fewer main bars stand side by side than there are hoop legs. Row 33 of the [work list](../../../../engineering/registry/WORK_BOARD.csv) holds this open point.

The diagonal cages of a coupling beam are two bars wide. One stands near each face, just inside the bars of the pier. The green mesh has horizontal bars and closed vertical hoops.
