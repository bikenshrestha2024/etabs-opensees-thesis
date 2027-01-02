# Members tab of the main NLTHA run

[Module](../../../../components/ui/member_details_tab.py) · [Drawings](member_drawings.py.md) · [Data](../nbc105/member_details.py.md) · [Form](trial_runs.py.md) · [Tests](../../../../tests/test_member_details_tab.py)

Open **46 MAIN NLTHA RUN.cmd**, or **Live trials & sizes** in either Studio, and choose the second tab.

1. Choose layout, member type, storey, member and zone. Steel braces and dampers are always in the list. M0 has neither, so the tab then goes to the nearest layout that has them and says so.
2. The table on the left lists strengths, cover, bars, hoops and limits. Long entries continue onto the next line. Resize the divider to reflow them. Ctrl+C copies the complete selected rows.
3. Choose a drawing: section, side view, 3D bars, stress and strain or hysteresis. Turn the mouse wheel to zoom at the pointer. Drag to move a drawing or to turn a 3D view. Double click to see one drawing large, and again to go back. The buttons **+**, **−** and **Whole drawing** do the same without a wheel.
4. Choose a finished earthquake run. For beam zones and columns the highlighted entries identify the exact installed section, cover, core and peak and limiting strains. The program verifies the completed identity and bar digest, maps the selected zone to the installed material tag and compares the saved law. A missing identity leaves the table unverified. Calculated only uses the latest details. The frame reference modulus and the initial slope of the nonlinear core law appear separately.

   Drawings of bar placement show the latest detailing. Earlier runs can have different bars. The strength plots and calculated loops follow the installed ID where available. If no calculated curve exists for an older zone, the table gives the saved peak and strain limit, and the plot identifies the gap. The recorded loop can still be read.
5. **Save picture** writes the drawing to a file. **Excel** and **Word** open the [report with all members](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_DETAILS/).

Every wall has its drawing, along X and along Y. When a drawing fails, the tab shows the reason and no picture, never the one of another member.

The concrete rows distinguish the frame core from the cover, and confined wall ends from the web. The coupling beam row identifies its shear hinge. The plain cylinder value there is a reference. The table displays peak strength to three decimal places and strain percentages to four.

When a run is selected the **Run** rows show the recorder filename, sample count and local time, selected end or hinge and signed extrema for the two plotted channels. Each extremum has its own time from the start of the interval. Sampled values can miss between-sample peaks. A local Z column response is displayed separately from the local Y benchmark. The frame axial range uses positive tension.

The wall assignment check compares the saved end-panel tag and law parameters against the pier reference. The two-hoop drawing does not establish confinement in a saved model. The wall panel curve includes reinforcement and excludes the separate plate. The damper entries distinguish the dashpot law from the design force and stroke targets.

The tab starts no solver and changes no run settings.


## Cover strain in the selected zone

A saved beam or column displays the most compressed sampled cover, its element and end, and the confined core strain at the same instant. If the cover cutoff is reached, review the local damage separately. The selected curvature trace can be on a different segment or end. Missing strain evidence cannot be counted as a clear check.

The drawings start with the [paired bars](../../../validation/20270102_PAIR_BARS/README.md), the set of new runs. The caption names the set of a marked run: earlier, latest or paired.
