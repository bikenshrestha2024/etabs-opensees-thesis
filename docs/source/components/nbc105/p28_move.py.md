# Rebuild verified linear domains with CHS and selected beam tracks

[Source](../../../../components/nbc105/p28_move.py) · [Methods and evidence](../../../validation/P28_MOVE.md) · [Regression tests](../../../../tests/test_p28_move.py)

The isolated worker accepts only the verified R90 P28 sources, never a history. Each layout has a distinct hash. The report recomputes the plan and validates the signed reaction files, floor masses and spectra before publication. Rejected or incomplete runs remain separate from the active models.

See [the rib-free trial](../../../validation/CHS457.md) for the shared solver, independent verification and GUI access.

[CHS457 reruns](../../../validation/CHS457_RECHECK.md) distinguish M45 and the net M60 wall trial. The domain card applies only to plated walls. The review geometry and the solver receipts are checked separately.
