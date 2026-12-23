# Tests of the PARDISO link

[Source](../../../tests/test_pardiso_system.py) · [Module guide](../components/nonlinear_time_history/pardiso_system.py.md)

A yielding frame must give the UmfPack displacements within 1e-10 of the largest one. A small matrix checks that the factor is reused while the coefficients stay the same. The tests are skipped when oneMKL is not installed.
