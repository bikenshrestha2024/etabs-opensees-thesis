# Joint 2434 in the shared-node M6 Kobe run

[m6_corner_view.py](m6_corner_view.py) creates one offline `Load_Path/Corner_2434.html` page. All geometry, time histories and controls are embedded locally. The script reads existing files and starts no solver. Keep this page in the private case directory.

## Generate the page

From the repository root, set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` folder. First produce an [end-transfer audit](m6_end_transfer.py.md) for at least one active orientation. The shared publication process also produces these audits.

```powershell
python -B tools/kobe_recovery/m6_corner_view.py "$env:M6_OPENING_ROOT/Load_Path"
python -B -m pytest -p no:cacheprovider -q tests/test_m6_corner_view.py
```

Append `--watch` to the first command to poll for new audited step counts every 30 seconds. Stop with Ctrl+C. Reload the HTML file to see a new export. A failed refresh leaves the previous snapshot in place. The page identifies its actual attempt, time limit and sample count. A missing orientation remains disabled.

## Read the drawing

Select a floor, wall, beam or damper in the drawing or the list. The member name contains the source object number. The tag is the native element ID. Expand **Global node coordinates** for all nodes of the selected element in their original order. The two inclined fluid viscous damper (FVD) lines show the first 39% of their chords so the surrounding mesh is legible. Their directions use the full undeformed chords.

Each time-slider position selects one accepted state. The arrows move one committed step. The history uses elapsed time, including nonuniform steps. The six component buttons change the visible global component for all 11 signed bars. Their common scale remains fixed for that component and orientation. The history range applies only to the selected end. The sum always uses the 11 unrounded actions at one time. Hover over a row for the value at recorder precision.

The [recorder](m6_joint_checks.py) reports element resisting forces in kN and moments in kN·m. Reverse the signs for actions applied by members to the joint. At this joint both dampers start at i. Their resisting force is −q times the unit vector from i to j. The sum includes frozen seismic gravity and actual damper forces. It excludes inertia, Rayleigh damping and multi-point constraint forces. The diaphragm couples UX, UY and RZ to the master. This display alone cannot prove dynamic equilibrium, connection capacity, calibration or full-record acceptance.

## Evidence checks

The script reads the active attempt names from `SharedPair/Pair.json` and selects the greatest completed audit step count for each exact attempt under `End_Transfer`. It reads only committed samples through the selected receipt and verifies prefix byte counts and SHA-256 digests for `Committed_Iterations.csv` and `Joint_Actions.csv`. Appended live samples stay outside the page until a newer audit is available.

The geometry, element map, assembly scope and three audit CSVs are checked against the receipt digests. The script reconstructs incident elements at node 2434, checks floor and coordinates, matches every tag and source, and compares all six signed sums with `Joint_Sums.csv`. It reprojects the two basic forces in `Projected_FVD.csv` with the staged 3D geometry and compares each vector with the recorded action. The absolute discrepancy must be below 10⁻⁸ kN or kN·m. The underlying [end-transfer audit](m6_end_transfer.py) owns the separate checks on native histories and the other monitored nodes.
