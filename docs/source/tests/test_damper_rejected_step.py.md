# Tests of a rejected step in a damped model

[Source](../../../tests/test_damper_rejected_step.py) · [Module guide](../components/nonlinear_time_history/building_exploratory.py.md)

A mass with a spring and a `ViscousDamper` loses the first attempt of its third step. The tests check that:

- without the recovery, the run stops on the damper's NaN force;
- with it, the full step is accepted on the next attempt, and displacement, velocity and damper force match a run without a rejection;
- a layout without FVDs keeps its earlier retry rules.
