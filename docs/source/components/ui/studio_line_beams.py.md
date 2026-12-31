# R90 coupling beam view

Use **Studio · Py** or **Studio · Tcl** in the direct window after **Write beam scripts + Studios**. Use the .cmd companion to reopen a linked view. Both Studio files draw 200 line segments for 100 coupling beams with the original shell panels removed. **Member groups → Coupling beams → Only** isolates the segments. Use the two separate column selections for the 1100 mm and 1250 mm sizes.

The Studio files are geometry views. Their native elastic beam symbols omit midspan joints and transfer elements. Use **Run beam model…** in the linked dock to open the verified [standalone solver](../model/r90_line_beams.py.md). Use **Output folder** for results. Changes in a review file are independent of the script and are excluded from the exchange writer. Rebuild the scripts when source inputs change.

The saved shell reference has a different topology. Its reinforcement, FVD sizing and previous drift results do not verify the current beam model. The [project adapter](../../../../components/ui/studio_line_beams.py) checks the header IDs and the solver tag mapping.

## Current floor schedule

Load the verified pair in the `Studios` folder beside the cases. Both project and source digests must agree before a review can open.
