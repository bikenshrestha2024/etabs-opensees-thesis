# Tests of the outrigger beam trials

[Test](../../../tests/test_outrigger_beam_trials.py) · [Trials](../../validation/20261230_OUTRIGGER_BEAMS/README.md)

- The size check of the engine accepts only the sizes of the trial and refuses the former ones. It stops when the engine text changed.
- The beam depth stays within a quarter of the shortest clear span, and no beam is wider than the column.
- The force of a brace pair on its beam is worked out by hand for 406.4 × 20 mm. The 508 × 18 mm tube must fail the diameter over wall limit.
- The recorded pull is the largest sum of two braces at one instant, not the sum of two separate peaks.
- In OpenSeesPy the released member and the fibre brace must act like a truss, and a fixed brace must not.
- The summary must count the members that are over and keep their reasons.
- The softest storey is found in both tests of NBC 105:2025 §5.4.1.2 from a small table with known stiffness.
- The fibres of a new beam stand at the depth of the design layers and keep the cover. A bar count that does not fill its layers, bars that stand too close and an unfinished design are refused.
- In the bar tables only the new beams and the raised walls change. Fewer wall bars than now are refused.
- The copied adapter and recorder are bound to the trial, and only the size check of its engine may differ from the present one.
- The run keeps the earthquake, the interval and all settings of the present building. Any other setting is named.
- A bar pack gives the same beam and column rows as a bar design: depth, legs that carry the vertical shear, moment strength and shear strength.
- The table of confined and unconfined concrete uses the section of the model. Wider hoops give less confinement.
- The list of checks shows the highest use of every check first.
- Raised web bars run down to the storeys below. The present bars stay as they were.

- The start file of a run opens no command window. All output, also that of the solver, goes to the log.
