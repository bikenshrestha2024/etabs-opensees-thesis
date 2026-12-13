# Taylor model handoff tests

[Tests](../../../tests/test_taylor_case.py) use synthetic geometry and workbook values, plus an isolated native OpenSeesPy transient with forty independent loaded links. They exercise matching, review hashes, stale/missing evidence, parameter edits, the isolated copy and piston demand screening. This fixture does not test the project, earthquake response, calibration or the adequacy of a building time step.
