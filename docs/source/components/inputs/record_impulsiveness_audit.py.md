# record_impulsiveness_audit.py — Sharpest acceleration reversals in an input record

**Python source:** [components/inputs/record_impulsiveness_audit.py](../../../../components/inputs/record_impulsiveness_audit.py)
**Current Git blob SHA:** 094c7cc0c34ee86c7ffa8ed9e17d398709663842
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Reads a PEER AT2-style record, lists the largest single-step jumps and 0.05 s window swings (in g) with their times, and pairs solver failure times with the nearest earlier swing.

## Explicit assumptions and known deficiencies
Read-only: it never edits, filters or smooths a record. The pairing is a diagnostic, not proof of cause. The window of 0.05 s is a default, not a code value. Not an NBC 105 record-acceptance check.

## Result on the Kobe RSN1120 matched pair (Saved_Project_V156)
Y component: largest swing 0.482 g in 0.05 s starting at 2.27 s (from +0.261 g at 2.27 s to -0.22 g at 2.32 s), 1.7 times the record peak (0.281 g); the largest single-step jump (0.166 g) is at 2.30 s. X component: largest swing 0.42 g at 2.37 s. In the YX orientation the Y record drives the building X axis, so the output column named ground_AccelX shows this reversal. The building roof acceleration in the replays stays smooth through 2.26 s; the drop is in the input, not a solver or recording artefact. Solver failures began at 2.48 s (storey 3) and 2.49 s (storey-13 windowed run), after both events.
