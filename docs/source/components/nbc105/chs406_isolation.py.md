# Reconcile M1 brace 1232

[Implementation](../../../../components/nbc105/chs406_isolation.py) · [Validation](../../../validation/CHS406_ISOLATION.md) · [Tests](../../../../tests/test_chs406_isolation.py)

After the [thickness study](chs406_thickness.py.md) has completed, use the same path arguments in `chs406_isolation.build(root, study, alternate)` in a fresh worker. The script authenticates the comparison receipt, design, signed member forces and net 20 mm solve. It enforces one Y period, common base shear, weight, load factors and eccentricity. It replays gross and net concrete with linear and P-Delta transformations. The two diagonal combinations in that four-case matrix must match the corresponding saved forces before publication to `study/Isolation/M1.csv`.
