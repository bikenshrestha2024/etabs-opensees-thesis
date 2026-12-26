# CHS406 placement and geometry tests

[Test source](../../../tests/test_chs406_views.py) · [Exporter](../components/ui/chs406_views.py.md) · [Full project checks](../../validation/CHS406_VIEWS.md)

Run `python -m pytest -q tests/test_chs406_views.py` in the project Conda environment. Synthetic fixtures cover trial identity, destination isolation, FVD pin changes, projected physical geometry, IFC materials and hollow sections, and the limited midpoint collapse allowed between the solver and Studio. The tests need no saved layouts or desktop applications. The actual seven-layout readback is documented separately.
