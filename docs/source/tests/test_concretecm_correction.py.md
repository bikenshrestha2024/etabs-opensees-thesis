# Tests of the wall-concrete correction

The unexpected-code test supplies the Windows platform to the module alongside the simulated library identity on every CI host. Reads return unexpected bytes and any attempted write fails the test. The interpreter platform and real library are untouched.

[Source](../../../tests/test_concretecm_correction.py) · [Module guide](../components/nonlinear_time_history/concretecm_correction.py.md)

- The installed library shows both errors, and the corrected copy gives the values of the corrected source.
- The library file keeps its SHA-256.
- `OFF` puts the original code back.
- 150 random strain histories stay within the strength of the concrete.
- Unexpected code or an unknown faulty library is refused.
- The building runner calls the correction and saves its evidence.

Native checks run in fresh processes and are skipped without the registered Windows library.
