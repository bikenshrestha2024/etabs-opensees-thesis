# NET20 Tcl export checks

[Test file](../../../tests/test_net20_tcl.py) · [Source guide](../components/nbc105/net20_tcl.py.md)

Run `python -m pytest -q tests/test_net20_tcl.py`. The tests check the force delta through the Self Weight pattern, reject a mismatch with the reference total and protect an existing target. Every actual export independently checks the model counts and gravity and mass sums in OpenSees.
