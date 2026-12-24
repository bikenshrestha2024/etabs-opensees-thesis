# Step performance tests

[Test](../../../tests/test_step_performance.py) · [Source](../components/nonlinear_time_history/step_performance.py.md)

A stand-in solver with a known clock checks the step size, the iterations, the last correction and both times of each row. A step whose recording fails must not appear. The summary must show which part of the record took the time. A half-written last row of a running run is skipped, and an older run without the file gives an empty summary.
