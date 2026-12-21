# Outrigger layouts in 3D

The [common device](inverted_design.py.md) is the default in all three damped layouts. Use the [joint review](inverted_review.py.md) for the matched controls, including the original-layout reference cases and the higher-speed trial. An alternative coefficient in the viewer changes only the displayed evidence.

Open `Joint_Review/Consistency/NodePhases/Layouts.html` from the private One_Metre study. The sizing link opens the [current inverted V results](inverted_review.py.md). The archive retains the earlier comparison. This offline page requires JavaScript. The [template](diagonal_view.html) contains a data marker and is intended for the [publisher](diagonal_view.py).

Choose M0 through M6, then L13, L25 or Both. Drag either view to rotate it. Click a diagonal or choose a bay to inspect it. Double-click the detail to restore its angle. A mouse wheel or the zoom buttons scale the main view. Focus a canvas and use arrow keys for rotation. With the frame hidden, coincident lines in plan or elevation may be hard to distinguish. Reset 3D restores the oblique view.

| Configuration | Retained steel X bays | Damper bays | Levels with braces |
|---|---:|---:|---|
| M0 | 0 | 0 | None |
| M1 | 10 | 0 | 13 |
| M2 | 0 | 10 | 13 |
| M3 | 28 | 0 | 13 |
| M4 | 18 | 10 | 13 |
| M5 | 56 | 0 | 13 and 25 |
| M6 | 36 | 20 | 13 and 25 |

Counts cover both levels. The page counts the current level selection, including hidden steel. M6 opens on L13 with the inverted V at C = 6,200. M2 and M4 also open with their selected coefficients. **Both** shows all 40 units. **Show trial** restores the selected geometry. In means the upper end is nearer the plan centre along that bay's axis. XY means X inward and Y outward. YX reverses this. Each single or parallel arrangement uses one of the two slopes, so mirrored bays can face opposite ways.

The [diagonal screen](diagonal_screen.py) supplies the nine layouts per damper model. The offset X drawing separates the two lines of action for clarity. The underlying crossed calculation has no such eccentricity. Parallel pairs share end work points. The numerical models do not establish fit, pin capacity or collision clearance.

V meets at the lower beam midpoint and inverted V at the upper. The [separate midpoint study](chevron_screen.py.md) uses existing beam nodes at the indicated coordinates. For inverted V, the reader checks the midpoint coordinates against the actual upper beam node for each pair. The detail shows that node and both device tags. The modal screen reports a model-wide sampled vertical force and its controlling node for the chosen C. That node can be in a different bay than the one in focus. Select **Beam forces** for the chosen V or inverted V trial CSV with the signed vertical peak and concurrent horizontal magnitude in each event. Investigate actual beam connectivity, collector loading, beam shear and moment, unbalanced vertical forces, eccentricity and out-of-plane restraint before use. See the [source review](nodal_sources.md) for force paths and limitations.

## Rebuild

With the reviewed checkout on PYTHONPATH and the research environment active, run from One_Metre.

```powershell
python -B -m tools.kobe_recovery.diagonal_view
```

The publisher verifies each plan against its Basis.json, each model against the plan, and each selected device against the regenerated schedule. M0–M5 read Fitted_Kobe/Inputs/M*/Gravity. M6 reads Joint_Review/Consistency/NodePhases/Audit/Domain. The plan and selection directories are Layouts_Study/Bases and Layouts_Study/Common/Selected. The [screening rankings](diagonal_select.py.md) and [apex reports](chevron_screen.py.md) supply the selectable values of C. The [sizing guide](inverted_design.py.md) lists each inverted V grid. M6 also includes the lower V at 5,471, 6,000 and 6,200. A successful rebuild replaces only Layouts.html. Keep this private file with the study because it embeds work points, source identifiers and hashes.

All geometry is in metres. Coordinates are rounded to seven decimals for grouping. The main view retains the source beam and column lines at the two selected storeys. The bay detail is a schematic bounding frame. Offsets, line widths and cylinder lengths serve legibility only. The viewer performs no analysis, editing or network requests. Run [the tests](../../tests/test_diagonal_view.py) from the checkout with `python -m pytest tests/test_diagonal_view.py`.
