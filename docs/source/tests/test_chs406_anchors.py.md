# CHS406 anchor regression checks

[Tests](../../../tests/test_chs406_anchors.py) · [Reproduction](../components/nbc105/chs406_anchors.py.md) · [Engineering limits](../../validation/CHS406_ANCHORS.md)

Run `python -m pytest -q tests/test_chs406_anchors.py tests/test_chs457_coupling_bars.py`. Small fixtures cover each bar mark, straight projected development at each end, the shallower roof detail, the diagonal crossing, the lower wall obstruction, plate geometry, positioning changes, missing archives and lost projected capacity. The shared signed-action tests include ESM and CQC input checks with IS initial effects retained separately. Use the full archive entry point for M0–M6 evidence.
