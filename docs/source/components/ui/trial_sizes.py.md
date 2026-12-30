# Trial sizes in Live NLTHA trials

[Reader and panel](../../../../components/ui/trial_sizes.py) · [Live trial monitor](trial_runs.py.md) · [Tests](../../../../tests/test_trial_runs.py)

Select a run in the progress table. The lower panel shows its study, layout, earthquake, direction, part and short identifiers for the model and reinforcement. The first row of the sizes table is the most numerous beam section. Read the remaining rows for exceptions. Sizes are in millimetres. Beam and column dimensions are width × depth, walls are gross thickness × pier length, and CHS is outside diameter × wall thickness. Damper Cd uses kN(s/m)^α. The plate replaces concrete within the gross wall.

* **Sizes** counts distinct members per section and lists the storeys where they occur. Filtering by storey gives the count on that floor.
* **Members and bars** shows the object, zone, longitudinal bar counts and diameters, links, wall cages, diagonal bars, brace assignments and device hosts. Find ID filters partial identifiers. The frame bar mix comes from actual fibre areas and does not describe the locations of individual bars.
* **Pin for comparison** holds a snapshot. Select another row and use **Changes only** to see differences. Sizes compares section counts and storey ranges. Use Members and bars to compare assignments, including different bar sets with the same dimensions. Scroll right for pinned details.
* The source menu includes **Prepared** inputs found on disk, including the isolated [B21 trial](trial_gorkha.py.md) and **T3 critical**. This is a preview of the saved setup. A prepared case has no implied run status. A new row selection returns to that run.
* **Members and bars** includes wall end hoop diameter and pitch, plus diagonal angle and tie diameter and pitch where recorded. Trial 3 assignments must point to their own study and layout in `OutriggerBeams/T3/Cases`.

## File checks

Each read starts at the selected run's full path. Identity.json binds Inputs.json and the recorded configuration. The reader checks the model data, model configuration, reinforcement and coupling input digests. It matches frame zones to model objects, checks the wall schedule against plated shell thicknesses and counts active members after damper host replacement. It reads no response histories. Unavailable or conflicting files leave the size table empty with an explanation.

A single background reader loads the geometry. Its cache retains compact member data keyed by path, model and configuration digests and file timestamps. Only the current selection updates the table. Refresh rechecks inputs. Closing the monitor cancels pending display work. The size reader has no solver controls. Numerical checks and acceptance are separate.
