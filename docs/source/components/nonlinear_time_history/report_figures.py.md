# Figures of the run report

[Source](../../../../components/nonlinear_time_history/report_figures.py) · [Run report](run_report.py.md) · [Result book](result_book.py.md)

Adds these figures to those of the [result book](result_book.py.md):

- the building in elevation with the furthest material state of every beam, column and wall
- the share of members in each state over time
- stress-strain loops of the cover, the confined core and the bars of the critical beam and column
- histories of axial force, shear, moment and torsion of the critical beam, column, pier and coupling beam
- the largest drift at the floor edge and centre, floor acceleration and floor twist at each storey
- the largest actions of beams, columns, piers and coupling beams at each storey
- the brace with the largest force
- the whole earthquake with the calculated seconds shaded
- the forces of the steel plate with the highest shear
- a sketch of the [beam axial release](../model/beam_axial_release.py.md)

A figure without recorded data is left out. States use one ramp from light to dark, with red only for a core past its strain limit. Colours were checked for colour-blind readers.
