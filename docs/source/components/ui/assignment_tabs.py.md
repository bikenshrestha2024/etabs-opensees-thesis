# Reinforcement cages and 3D assignments

[Studio source](../../../../components/ui/assignment_tabs.py) · [Drawing data](assignment_geometry.py.md) · [Run form](studio_damped_nltha.py.md) · [Tests](../../tests/test_assignment_tabs.py.md)

The Depth650 run form in both Studio editions mounts these views in its existing notebook. Call `add_assignment_tabs(book, cases_root, layout="M0", model_sha256=...)` from a Tk host. The root may be the folder holding M0–M6 or an individual layout. Supply the current SHA-256 to check it against the registered model pair before showing either drawing. The data loads on first use. No solver, job submission, pause, queue update or model rewrite is involved.

## Tab 13 · Reinforcement cages

Choose the layout, model, storey and member. Find searches object numbers, pier labels and beam zones. Gold highlights changes from the saved schedule to Cage17, including plate changes. Select **Changes only** to narrow the list. The same reinforcement schedule applies across the seven layouts of each registered version.

| Member | Diagram | Interpretation |
|---|---|---|
| Beam | Local section by start, middle where present, and end | Centres follow the mechanical fibres. Side bars apply per side. A red bar is Ø40. |
| Column | Local section including both diameters in cage D | Coordinates come from the recorded centre list. The outline indicates the perimeter tie only. |
| Shear wall | Plan through a pier with the central plate in red | The section list gives gross thickness × pier length. The net concrete thickness splits equally around the plate. End counts apply per end. |
| Coupling beam | Elevation across the opening | Each line denotes one diagonal group. Read bar counts, angles and hoop details in the schedule. These headers have no embedded plate. |

Dimensions are in mm. Fine marks have a minimum visible size. Wall web and boundary bars, links, ties and diagonal groups are schematic. The stored **ALL_ENDS** confinement idealisation can extend beyond the nominal end details. Use the engineering schedules and connection reviews for anchorage, bends, splices, cover and constructability.

## Tab 14 · 3D assignments

Drag to rotate. Right-drag to pan and use the wheel to zoom. **3D**, **Plan** and **Front** reset the fit. Click a member for dimensions or device properties. Double-click a beam, column, wall, plate or header to open its cage. The shared storey filter isolates one level. The **Revit IFCs** button appears when the cases folder contains `REPORTS/AssignmentIFC`.

The drawing uses member axes, slab and wall outlines, and plate centre planes. Each plate fills a continuous pier between consecutive floors. Thickness varies independently from pier width. Inspect the four coupling beams per storey separately. CHS and FVD legs meet at the beam midpoint. **Replaced hosts** adds dashed original full-bay host lines for reference. Their retained mass does not create another active leg.

| Version | Plate thickness, mm | Basis |
|---|---|---|
| P36 | 36 at storeys 1–25 | Gorkha XY witness for every layout |
| Taper17 | 55 at 1–2, 45 at 3–4, 36 at 5–25 | Cage17 candidate on the Taper17 geometry |
| Five-level preview | 55 at 1–2, 50 at 3, 45 at 4, 40 at 5, 36 at 6–25 | Unsolved display overlay on Cage17 |

All views are for review. The dropdowns do not change the input cards, live runs, or queued jobs. A trial drawing makes no statement about final sizes or code acceptance.
