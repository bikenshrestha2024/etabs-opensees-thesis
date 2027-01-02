# Drawings of a member

The Members tab passes the installed section ID alongside the bar schedule when a run is selected. Only its own calculated loop can be paired with the recorded motion. An unknown curve leaves the recorded trace alone. The stress plot marks the recorded input peak and strain limit in that case. Section placement drawings stay on the latest schedule and are labelled separately for earlier runs.

[Module](../../../../components/ui/member_drawings.py) · [Data](../nbc105/member_details.py.md) · [Tab in the form](member_details_tab.py.md) · [Tests](../../../../tests/test_member_drawings.py)

`figure(member, layout, view, zone, loop)` draws one member. `views(family)` lists the views of its kind.

| View | Shows |
| --- | --- |
| Overview | Section, 3D bars, side view, place, stress and strain, hysteresis |
| Section, Side view, From above, 3D bars | Bars and hoops to scale. A beam has one cut between the columns and one inside the column |
| Side view and 3D view of a brace or damper | The bay to scale with its beams, columns and walls. End plates and pins are a sketch |
| Place | The member in the floor plan and its storey |
| Stress and strain | Unconfined and confined concrete, and the steel |
| Hysteresis | The calculated loop, and the recorded loop of a finished run in orange. A small recorded loop is also drawn enlarged in the corner, with its lowest and highest values |
| Force and speed | Signed dashpot law and design force target in both directions |

The frame section test bends about local Y at a fixed compressive load. A recorded local Z response appears alone. Vertical RC panel histories include reinforcement, so the wall plot shows that recording separately from the concrete reference law. The drawing of two closed hoops is a detailing reference. The label **Assigned** requires agreement of the end panel peak and limiting strains and peak strength with the finished model.

The [OpenSeesPy ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) places a spring in series with the nonlinear dashpot. The force law uses the signed velocity across the dashpot. Recorded movement covers both terminals of the device. The calculated sine cycles identify amplitude and period. Force and stroke targets require independent device qualification.

A wall shows the length of both boundary elements and of the central part, in the section and in the side view. The section of a 4 m or 6 m wall has two parts: the whole wall to scale at the top and one end enlarged below it, so that the bars can be read. The 3D view has the true length. Each boundary element is 0.2 times the wall length, NBC 105:2025 Annex A §5.3(2), printed p. 78.

Number and size of the bars are the ones of the model. Hoops and ties have their real thickness in a section. They are not rounded to whole pixels, because a tie of one pixel could then disappear in the small overview. The legs stand at even distances. Every stirrup corner of a column holds one bar or a pair. Beam bars are straight and every one has its own stirrup leg. A wall end has one hoop on each side of the steel plate and a tie at every main bar. Orange dots are small bars Ø12 that hold stirrup corners without a main bar. They are not counted.

The diagonal cages of a coupling beam are two bars wide. One stands near each face, just inside the bars of the pier. The green bars stand around them: four main bars at the top and at the bottom, side bars at both faces, and an outer and an inner stirrup.

Second bars of a wall are violet in the section, the side view and the 3D cage. They touch the first bars along the wall. See [paired bars](../../../validation/20270102_PAIR_BARS/README.md).
