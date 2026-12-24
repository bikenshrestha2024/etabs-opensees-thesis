# Beam axial release tests

[Test](../../../tests/test_beam_axial_release.py) · [Module](../components/model/beam_axial_release.py.md)

One fibre beam is bent in OpenSeesPy with its ends held apart by a rigid floor. With the release it must bend like a beam whose ends are free, and without it the false compression must appear. Bending, shear and torsion stiffness must not change. The reported lengthening must equal the movement of the free beam. The run setting must reach the model, and a run without the setting must build the old beam.

- Beams with compatibility torsion get 10 % of the torsional stiffness in the designed nonlinear section, and other beams keep all of it.
