# Tests of the outrigger beam trials

[Test](../../../tests/test_outrigger_beam_trials.py) · [Trials](../../validation/20261230_OUTRIGGER_BEAMS/README.md)

- The size check of the engine accepts only the sizes of the trial and refuses the former ones. It stops when the engine text changed.
- The beam depth stays within a quarter of the shortest clear span, and no beam is wider than the column.
- The force of a brace pair on its beam is worked out by hand for 406.4 × 20 mm. The 508 × 18 mm tube must fail the diameter over wall limit.
- The recorded pull is the largest sum of two braces at one instant, not the sum of two separate peaks.
- In OpenSeesPy the released member and the fibre brace must act like a truss, and a fixed brace must not.
- The summary must count the members that are over and keep their reasons.
- The softest storey is found in both tests of NBC 105:2025 §5.4.1.2 from a small table with known stiffness.
