# P28 collector trial tests

[Tests](../../../tests/test_p28_collector_trial.py) · [Calculation and references](../components/nbc105/p28_collector_trial.py.md)

Run `python -m pytest tests/test_p28_collector_trial.py tests/test_p28_plate_path.py -q` in the project environment. The synthetic cases cover cap bearing, eccentric pull, exclusion of one occupied leaf, empty grid rejection, revised D36 reinforcement and excessive axial demand, four-edge and free-end force differences, and an IFC crossing with no double-counted material. Pinned M0–M6 input data are required only to rebuild the optional study.
