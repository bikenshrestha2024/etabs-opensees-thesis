# CHS457 detail ifc tests

[Source](../../../tests/test_chs457_detail_ifc.py) · [Module](../components/ui/chs457_detail_ifc.py.md) · [Scope](../../validation/CHS457_DETAIL.md)

Replay foundation grids from the published CSV. Reject a duplicate replacing one action, count unique heads, check stud and head dimensions and verify clearance at the middle cross wall. The test does not perform a Revit clash review. Run `python -m pytest -q tests/test_chs457_detail_ifc.py` from the project root.
