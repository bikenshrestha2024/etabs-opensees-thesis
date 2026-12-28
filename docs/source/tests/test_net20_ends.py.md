# NET20 brace receiver tests

[Test file](../../../tests/test_net20_ends.py) · [Source guide](../components/nbc105/net20_ends.py.md) · [Review](../../validation/NET20_ENDS.md)

Run `python -m pytest -q tests/test_net20_ends.py tests/test_brace_end.py` in the project environment. The tests compare the original 310-stud design with the independent elastic corner solution and exercise equilibrium, the two sets of anchor geometry, concrete capacity, grade and bar area, sagging and hogging resistance, receiver orientation, link phasing, modal corners and independent peak labels. The incomplete study test checks rejection of missing files. These are numerical regressions. They do not certify installation or cyclic performance.
