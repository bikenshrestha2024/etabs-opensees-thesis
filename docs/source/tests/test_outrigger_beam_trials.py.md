# Tests of the outrigger beam trials

[Test](../../../tests/test_outrigger_beam_trials.py) · [Trials](../../validation/20261230_OUTRIGGER_BEAMS/README.md)

- The size check of the engine accepts only the sizes of the trial and refuses the former ones. It stops when the engine text changed.
- The beam depth stays within a quarter of the shortest clear span, and no beam is wider than the column.
- The force of a brace pair on its beam is worked out by hand for 406.4 × 20 mm. The 508 × 18 mm tube must fail the diameter over wall limit.
- The recorded pull is the largest sum of two braces at one instant, not the sum of two separate peaks.
- The common M5 sensitivity covers 168 distinct zones per scenario. A regression checks the link demand at beam 577, counts unique beams, and keeps the zero residual compression case separate.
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
- Every layout gets the same 56 beams and keeps all other parts: steel braces, dampers, columns, walls. A wrong number of braces or another change stops the build.
- Each layout is built from its own parent with the same plates.
- Stronger bars raise the shear for the hoops only where the brace pull does not already give them.
- A beam zone that is over in one layout gets the most steel of all layouts at the top, at the bottom, at the sides and in the hoops. Beams that pass everywhere keep their bars.
- The report lists every changed beam zone with its bars now and before.
- The common wall bars are the most that any layout asks for, and the input stays as it was.
- A solved limit state is not solved again.
- The report of all layouts counts members and drifts that are over and refuses a layout without ULS or SLS.
- Both Studio editions of one layout must hold the same members. Files of other layouts do not disturb the count.
- The dampers replace exactly their own brace legs and have the fixed size of the study.
- Beams are checked with the bars of every piece. A layout without a brace has two zones of its own, but the common bars have three.
- Two runs are compared check by check, with the deciding checks only.
- A queue sees the live runs of an earlier queue, replaces the lock of a dead one and refuses to work beside a live one. It waits after the PC was asleep, and holds after two runs in a row without a result.
- The publisher takes each finished run once, waits until the queue has compressed it, and has its own folder and clone, apart from those of the present building.
- The queue takes one earthquake and one direction at a time, with M0 to M6 in each. It never starts a finished, running or stopped run again, and it waits for memory, disk space, a free place and the end of a pause.
- The common nonlinear input needs a pass of every member in every layout.
- Raised web bars run down to the storeys below. The present bars stay as they were.
- The start file of a run opens no command window. All output, also that of the solver, goes to the log.
- The report counts, for every layout, the beams and columns that would be over if a buckled brace held nothing. This upper case is not the rule for the result.
- On Windows the launcher test uses a temporary stand-in that writes its completion only after the launching shell exits. It checks for a missing console handle. The test never launches a solver.
- The IFC export tests cover damper counts and reject displaced device legs before writing geometry.
