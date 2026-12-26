# Verifying the plate anchor calculations

[Tests](../../../tests/test_chs457_plate.py) · [Reader](../components/nbc105/chs457_plate.py.md) · [Scope](../../validation/CHS457_PLATE.md)

Run `python -m pytest -q tests/test_chs457_plate.py tests/test_chs457_walls.py` from the repository root. No private solver files are required.

- Apply the six unit cuts separately. Sum the full grid in global axes using cross products about the original base. Recover the identity matrix for both wall directions and all five anchor grids.
- Verify 28 or 24 stud columns on the two middle X extensions, head clearance at Y12, equal pitch, symmetry, and the separate above-ground count. Refuse any foundation pitch that leaves less than the trial 25 mm clearance.
- Compare the four extreme points with the full static grid. Check all 64 vertices of an unsigned six-component spectrum box against its projected bound.
- Detect the Qi equation discrepancy and keep the published numerical difference in the bending control visible.
- Check spacing, grouped anchors, cover limits and refusal of incomplete layouts, receipt mismatches or overlapping output paths.

The independent archive replay is documented in the validation note. The tests verify arithmetic and failure handling. They establish no concrete, weld or cyclic capacity.
