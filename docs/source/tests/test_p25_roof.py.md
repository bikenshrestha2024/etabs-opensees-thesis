# Roof detail regression tests

The D32 two-leaf trial also tests the analytic obstruction to staggered full-width rectangular hoops over all four possible row subdivisions at five link diameters.

[Tests](../../../tests/test_p25_roof.py) · [Design basis](../components/nbc105/p25_roof.py.md)

Run `python -m pytest -q tests/test_p25_roof.py` from the repository root. These tests check finite bar clearance including a collision fixture, explicit axis counts and group widths, separate shifted geometry, complete and unique combinations, non-finite action rejection, the recorded force maximum, and public output reproduction. Fabrication constraints, link routing and composite action require independent verification.
