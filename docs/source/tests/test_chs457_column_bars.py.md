# Shared M45 column detail tests

[Source](../../../tests/test_chs457_column_bars.py) · [Calculation](../components/nbc105/chs457_column_bars.py.md) · [Engineering scope](../../validation/CHS457_COLUMN_BARS.md)

Run `python -m pytest -q tests/test_chs457_column_bars.py` from the repository root. Tests exercise single-link confinement, the ban on bundles in this proposal, same-end spectrum bounds, paired sway moments and joint steel. The published CSV checks require a common schedule, identical bar centres through the transition, all 42 layout and action families and the full 900 joint directions. Update numerical checks only after inspecting a changed input or re-evaluated demand.
