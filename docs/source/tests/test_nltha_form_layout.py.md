# Test of the nonlinear run form

[Source](../../../tests/test_nltha_form_layout.py) · [Module guide](../components/ui/studio_damped_nltha.py.md)

Opens the form for an empty case. It checks that the nine sections are there in order, that no two fields of a section share a place in its grid, that the **Hinge pinching** choice starts at `TESTED`, that section 7 holds Start all, Pause all, Resume all and Stop all, and that section 8 begins with Start selected. One test presses Start selected on a stopped run. The same run starts again once and a run that already works stays alone.

It also checks that no button is cut off on a small screen and that the sections move to the next row where the window ends.
