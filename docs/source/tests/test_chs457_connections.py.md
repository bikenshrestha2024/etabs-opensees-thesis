# CHS457 connection tests

[Tests](../../../tests/test_chs457_connections.py) · [Source and replay](../components/nbc105/chs457_connections.py.md) · [Calculation basis](../../validation/CHS457_CONNECTIONS.md)

Use `python -m pytest tests/test_chs457_connections.py -q` in the project environment. Cases check gross section area, fork-load imbalance, pin-hole and shear-plane limits, incomplete and nonfinite force inputs, isolated OpenSeesPy equilibrium and absence of corner-angle web credit. Numerical balance alone cannot qualify a connection or the building.
