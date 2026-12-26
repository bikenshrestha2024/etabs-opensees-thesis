# Tests of the Revit files with the common sizes

[Test](../../../tests/test_common_revit.py) · [Module](../components/ui/common_revit.py.md)

A small model with one member of each kind must give the common sizes: ribs of 84 × 15 mm that touch the tube, one 28 mm plate, and concrete on both sides that fills the wall exactly once. The older study must keep its 90 × 14 mm ribs.

The file must name its layout and contain no broken reference. The button may only open files that belong to the exact saved model. Other sizes than the common ones must stop the export.
