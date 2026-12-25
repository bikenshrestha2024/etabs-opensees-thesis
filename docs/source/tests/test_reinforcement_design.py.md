# Reinforcement design tests

[Test](../../../tests/test_reinforcement_design.py) · [Design](../components/nbc105/reinforcement_design.py.md) · [Model](../components/nonlinear_time_history/designed_reinforcement.py.md)

Section strengths are compared with hand calculation. OpenSees bends the fibre section of a designed column, which must reach its design strength. A small shell wall with known loads must return the same N, V and M at each cut. A column section with two cover layers must give the moments of eight layers within 2%. The beam grid must give the vertical bending moments of a much finer grid within 1% over a full cycle. A wall end without a required zone must keep its web bars and get code hoops with confined concrete, and both panels must list their strain limits. The panels at the wall edges must be saved with the steel. A design of another model and a member without bars are refused. The check table never passes a run that is missing.

## Column hoop selection and results

A 1250 mm column example checks that the 16 bar arrangement lacks hoop positions and the 36 bar trial meets the calculated outer dimension and minimum area.

## Members beside braces and connected walls

The raised earthquake part stops at the brace yield force and stays between 1.375 and 2.75. The connection force is 1.1 × 1.25 × yield. Piers joined by coupling beams count as one wall, and piers without a coupling beam stand alone. A coupling beam keeps its own span and depth and fails when it is wider than a pier it joins.

A beam across the plane of a brace keeps the ordinary combinations. The pull along the beam line is the horizontal part of the raised force and stops at yield. Slabs and dampers join the summary only when they were designed.

## Directions of the nonlinear runs

One full direction counts an earthquake pair. The row for both directions must stay `REVIEW` until XY and YX are finished, and a short record must not count.

The combinations of both limit states and both earthquake methods are tested in [test_combination_checks](test_combination_checks.py.md).

The horizontal wall bars carry the shear limit of the section in every wall, or a chosen multiple of the analysis shear up to that limit, while every use ratio stays the same. Bars must exist up to that limit for each wall thickness in use. The code check grades whole walls through their openings only when the run saved that check.

## Exported-size control and coupling check

Check Fe500 development by concrete grade and the straight-bar seat length at a shared pier.

`test_a_third_bar_at_each_corner_closes_the_gap_below_the_steel_limit` checks the count, the 4% limit, the saved row, the fibres of the nonlinear model and the gain in bending strength under tension.

`test_a_tube_with_welded_ribs_takes_the_curve_of_a_welded_box` checks that ribs move a brace from curve a to curve b, which lowers the buckling strength of the same section.
