# Plate comparison window

[Code](../../../../components/ui/plate_comparison.py) · [Runs](plate_batch.py.md) · [Tests](../../../../tests/test_plate_comparison.py) · [Review 40](../../../validation/20261229_REVIEW40/README.md)

Tab 16 of the Depth650 Studio form. `python -m components.ui.plate_comparison` opens it in its own window.

The standalone window also offers [Live trials](trial_runs.py.md) and [Hibernate PC](studio_hibernate.py.md). The embedded tab shares these actions with the parent form.

- The top table compares three M5 buildings with different wall plates.
- The lower table shows the short nonlinear runs with 36 mm plates. It can be filtered by layout, earthquake and direction.
- The buttons open the trials with 55 mm plates in storeys 1 to 5, the effect on each member, the sizing trials and the coupling beams.
- Every table is checked against its SHA-256 or its line in `REPORTS/INDEX.csv` before it is shown.

Red marks a shear screen above 1. That is a prompt to look closer, not the pass or fail rule of the nonlinear runs.

## Review 50

Member impact displays the event and part and filters by motion. This keeps M5 Gorkha XY and Kocaeli XY distinct in the same 690-row register. Older records keep empty event and part fields where appropriate.
