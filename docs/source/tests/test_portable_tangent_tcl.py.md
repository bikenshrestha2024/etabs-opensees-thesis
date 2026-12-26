# Standalone Tcl tangent checks

[Test file](../../../tests/test_portable_tangent_tcl.py) · [Method](../../validation/NET20_TANGENT.md)

Run `python -m pytest -q tests/test_portable_tangent_tcl.py` in the project environment. The file uses native OpenSees from Conda or PATH when installed. A single preloaded column has a known analytical shear. A separate 25-storey chain exercises the production Tcl eigensolve, participation and CQC pipeline, checks all six ULS cases and compares each scaled inertial resultant with the CQC support and first element end forces. The rejection test covers a PDelta offset and a separate linear transformation.
