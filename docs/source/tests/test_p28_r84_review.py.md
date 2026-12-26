# R84 history comparison tests

[Tests](../../../tests/test_p28_r84_review.py) · [Reader guide](../components/nbc105/p28_r84_review.py.md)

Run `python -m pytest -q tests/test_p28_r84_review.py` in the project Conda environment. Coverage includes record pairing, full-record and truncated solver duration, elapsed time agreement, simultaneous force channels, interrupted CSV writes, beam segment identity, completion receipt consistency and protection of the original study directories. The synthetic fixtures do not start the structural solver.
