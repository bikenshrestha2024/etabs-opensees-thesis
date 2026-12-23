# Rejected steps

[Source](../../../../components/nonlinear_time_history/rejected_steps.py) · [Test](../../tests/test_own_checks.py.md) · [Failure evidence](failure_evidence.py.md)

Writes one CSV row for each rejected solver attempt of a nonlinear building run. After a rejection OpenSees still holds the last displacement change. [`failure_evidence`](failure_evidence.py.md) maps its largest entries to joints. This module adds the size of the change, the share of the largest entry in the sum of squares, the joint position and the wall, frame and other members at that joint.

The table is extra evidence. If it cannot be written, the run log says so and the recovery goes on unchanged. It never changes the tolerance, the methods or the model.

The sum of squares mixes metres and radians, as the OpenSees `NormDispIncr` test does. The members at a joint are candidates, not a proven cause.
