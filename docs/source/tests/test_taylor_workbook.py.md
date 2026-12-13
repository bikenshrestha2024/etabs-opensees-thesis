# Taylor workbook regression tests

Run `python -m pytest -q tests/test_taylor_workbook.py` from the repository root. The [tests](../../../tests/test_taylor_workbook.py) read the published template and edit only temporary copies with synthetic demands and IDs. They check the [reader](../components/sections/taylor_workbook.py.md) against independent calculations of series stiffness, parallel bounds, per-unit force and full stroke. They also exercise exact coefficient selection, peak demand, model overrides, fit, incomplete inputs, duplicate IDs, stale Excel results, altered tables and altered formulas.

Geometry matching, engineering review, supplier qualification and coupled analysis need separate evidence.
