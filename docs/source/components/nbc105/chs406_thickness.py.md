# Alternative CHS thickness test

[Implementation](../../../../components/nbc105/chs406_thickness.py) · [Validation](../../../validation/CHS406_THICKNESS.md) · [Tests](../../../../tests/test_chs406_thickness.py)

The module verifies the pinned external 20 mm model before each solve and extraction. Each active CHS assignment must match the member ID, endpoint nodes, area and moments of inertia. The section weight change is applied once to the existing model. The node-by-node mass delta and the counterpart preload must agree before publication.

Call `solve(root, alternate, name)` once in a clean worker for each of M1 and M3. It records the solver output in `alternate/Run/name.log`. Then call `build(root, study, alternate)` with pathlib paths. Both thicknesses are read back from independent runs, verified against the corresponding receipts and reprocessed through the same section-force equations. Only comparison CSVs are written to `study/Thickness`.
