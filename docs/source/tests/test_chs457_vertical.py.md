# Vertical wall schedule checks

[Source](../../../tests/test_chs457_vertical.py) · [Module](../components/nbc105/chs457_vertical.py.md) · [Design assumptions](../../validation/CHS457_VERTICAL.md)

Run `python -m pytest -q tests/test_chs457_vertical.py` from the repository. The tests compare tensile construction-joint demand with the NBC expression, reject axial forces outside the interaction curve and test area, spacing and confining link bounds. The published checks include 225 locations and 11,025 unique action rows. They preserve the practical congestion flags and independent stability sensitivity. No native analysis is launched.
