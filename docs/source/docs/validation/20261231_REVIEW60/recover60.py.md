# Trial 3 report recovery and confinement, recover60.py

[Source](../../../../../docs/validation/20261231_REVIEW60/recover60.py) and [review](../../../../validation/20261231_REVIEW60/README.md)

From the Windows repository root pass M0, M1 or M3 and an unused staging directory. Valid only for an already finished T3 job missing its entire native report. Verifies completion, hashes and the linear design file. Rejects any existing report folder and any known conflicting worker. Never starts a solver or releases a queue.
