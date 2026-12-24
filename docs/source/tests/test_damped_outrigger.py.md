# Damped-outrigger runner and form tests

[Source](../../../tests/test_damped_outrigger.py)

Checks solver selection, reuse and refresh of a kept factorization, step halving, input limits including the core options, the tolerance and time step of each model level, the longer-component clock, host-brace removal, the command shared by form and terminal, worker and memory limits, stop records and result rows. Uses stub solvers. Native response is checked by separate case runs.

The preset must release the beams, and the report buttons must call the report command. A run that stops still draws its result book and keeps its own error. Partial checks use the saved design and refuse another model.

## Recorder audit and stiffness review

The preview test checks that the matched design can be screened with file output disabled.

## Finished nonlinear runs

A finished fully nonlinear run must show as a full record with its drift and base shear, and the queue must not start it again. A short trial must stay a trial.
