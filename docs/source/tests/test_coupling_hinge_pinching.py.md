# Tests of the coupling-beam hinge pinching

[Source](../../../tests/test_coupling_hinge_pinching.py) · [Module guide](../components/sections/coupling_beam_hinge.py.md#pinching)

The tests drive one hinge in OpenSees. The first loading must follow the same strength curve as before. Reloading must start at 0.15 of the strength on the other side of zero and run straight to the last peak, at three rotations. Three full cycles must take 8 to 20 % less energy. An irregular path of 60 random peaks must stay within the strength and give no invalid number.

They also check the run setting: `TESTED` is the start value, `NONE` stays selectable, any other word is refused, and the GUI command passes the choice on.
