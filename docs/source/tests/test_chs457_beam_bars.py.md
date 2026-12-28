# CHS457 M45 beam schedule tests

[Source](../../../tests/test_chs457_beam_bars.py) · [Builder](../components/nbc105/chs457_beam_bars.py.md) · [Design limits](../../validation/CHS457_BEAM_BARS.md)

Run `python -m pytest -q tests/test_chs457_beam_bars.py`. The tests exercise half-live recovery, wall face offsets and opposing sway forces. They verify common floor bands, action coverage, face restoration and rejection of changed capacities. Exterior bent returns and unresolved support details stay visible.
