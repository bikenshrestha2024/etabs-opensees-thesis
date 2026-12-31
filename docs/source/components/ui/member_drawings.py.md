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

Number and size of the bars are the ones of the model. The stirrup legs stand at even distances and the main bars in their corners. Orange circles are corners that still need a small bar. In 770 of 1,778 beam zones fewer bars stand side by side than there are hoop legs. Row 33 of the [work list](../../../../engineering/registry/WORK_BOARD.csv) holds this open point.

The diagonal cages of a coupling beam are two bars wide. One stands near each face, just inside the bars of the pier. The green mesh has horizontal bars and closed vertical hoops.
