# Regression checks for the CHS406 joint envelopes

[Test file](../../../tests/test_chs406_ends.py) · [Source guide](../components/nbc105/chs406_ends.py.md)

Run `python -m pytest -q tests/test_chs406_ends.py`. The tests cover a 350 mm shortfall, changed hook planes, straight roof and footing dimensions, rejection of a changed column diameter, hoop path feasibility and a perpendicular layer crossing. They exercise isolated geometry, independent of any solver or approved reinforcement drawings.
