# Own check tests

[Test](../../../tests/test_own_checks.py) · [Checks](../components/validation/own_checks.py.md) · [Run health](../components/nonlinear_time_history/run_health.py.md) · [Rejected steps](../components/nonlinear_time_history/rejected_steps.py.md) · [Crack friction](../components/validation/crack_friction_check.py.md)

- A one-element wall model must show no jump at friction 0 and a jump at friction 0.8.
- A designed pier with friction 0.5 must be 15 to 30% softer in shear than with 0.8.
- A two-spring model whose solver cannot converge must name the joint that moved, its share and its members, and must stop as before when the table cannot be written.
- Made-up run folders must give each state, including a reused process number and a stuck step.
- Every check needs a command whose files exist. A failing part must mark the check as failed and keep its log.
- The three entry points must open tab 7.
