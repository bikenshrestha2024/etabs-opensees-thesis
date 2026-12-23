# Wall solver sequence tests

[Test](../../../tests/test_wall_tangent_solver.py) · [Module](../components/nonlinear_time_history/runner_and_gui.py.md) · [Study](../../validation/20261223_WALL_TANGENT/README.md)

A cracked wall panel in OpenSeesPy is cycled to 0.5% drift at 0, 3 and 6 MPa. The `KRYLOV_ONLY` methods must finish every cycle at a tolerance of 1e-6. A stand-in solver checks that this strategy tries both Krylov methods before it halves a step, always at the same tolerance. The smallest step must keep the long iteration limits.
