# Signed wall and anchorage tests

[Checks](../../validation/CHS457.md) · [Test code](../../../tests/test_chs457_walls.py) · [Reader guide](../components/nbc105/chs457_walls.py.md)

Run `python -m pytest -q tests/test_chs457_walls.py`. Fixtures verify static case separation, signed cancellation at a shared node, force-couple equilibrium, concurrent peak selection, recorder widths and unique tags, incomplete layout status, and isolation of the source directories. These tests do not invoke a solver.
