# Tests of the faster damping form

[Test](../../../tests/test_damping_same_forces.py) · [Source](../components/nonlinear_time_history/damping_regions.py.md)

A small model with beams, walls and an elastic slab checks five points:

- Both forms give the same damping force at every node.
- A shaken model has the same motion and the same iterations with both forms.
- The velocity used for the comparison is removed again.
- A slab with its own mass keeps the usual form, because the element mass then matters.
- Another element type than `ShellMITC4` is refused.
