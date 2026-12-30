# Tests of the trial runs

[Test](../../../tests/test_trial_runs.py) · [Trial runs](../components/ui/trial_runs.py.md) · [Bar pack](../components/nonlinear_time_history/bar_pack.py.md)

- Trials are found at their places below the outputs folder, the newest first. A run without an identity file is left out.
- A trial counts as alive only while its worker holds the lock, whatever its progress file says. Other runs keep their own check.
- The form row shows the reached second and the live drift, stays under its layout in the filter, shows a requested pause, and says **Ended early** when the worker is gone.
- A layout without dampers shows no damper force.
- The report of a bar pack works with and without the linear results. A usual bar design is not changed.
- The command line prints the same rows.
- Live monitoring distinguishes the first and common reinforcement sets, checks the process identity and leaves worker control untouched when closed. External trials cannot enter the ordinary queue through a mixed selection.
- Every wall panel is checked with the steel plate on its own nodes, so 545 mm of concrete fits a 55 mm plate and 564 mm does not.
