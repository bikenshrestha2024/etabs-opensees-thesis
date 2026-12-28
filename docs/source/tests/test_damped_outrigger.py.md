# Damped-outrigger runner and form tests

[Source](../../../tests/test_damped_outrigger.py)

Checks solver selection, reuse and refresh of a kept factorization, step halving, input limits including the core options, the tolerance and time step of each model level, the longer-component clock, host-brace removal, the command shared by form and terminal, worker and memory limits, stop records and result rows. Uses stub solvers. Native response is checked by separate case runs.

The preset must release the beams, and the report buttons must call the report command. A run that stops still draws its result book and keeps its own error. Partial checks use the saved design and refuse another model.

## Recorder audit and stiffness review

The preview test checks that the matched design can be screened with file output disabled.

## Finished nonlinear runs

A finished fully nonlinear run must show as a full record with its drift and base shear, and the queue must not start it again. A short trial must stay a trial.

## Damper columns, coupling-beam sizes and compression

Peak damper force and stroke must be read from a finished and from a stopped run, and M0 must say that it has no FVD. A saved demand of another coupling-beam size must not be used again. A finished run must be compressed.

## Memory during the set-up

A first run of a layout that is still setting up holds the next start until its log shows the first gravity step. With 7 GB free no further run starts.

Once the coupling-beam solution of the same model and limit state is saved, the run counts with its normal budget from the start. A saved SLS file does not count for a ULS run.

The stand-in case has no model file, so these tests switch the check of the current building off. That check has its own [tests](test_common_sections.py.md).
