# Plain script tests

[Test](../../../tests/test_direct_script.py) · [Source](../components/model/direct_script.py.md)

A small frame with fibre columns, a shell floor, a rigid diaphragm and gravity is shaken until it yields. The script written from it runs in a new process without this project. Every floor displacement must be the same number.

Other tests check that the script imports only OpenSeesPy and the standard library, that zero seconds gives the model and its reaction only, that `wipe` starts again, that a solver object becomes `UmfPack`, and that speeds put back to zero are left out. A command that cannot be written must be named, and must not stop the run.

The standalone tests use a small elastic domain with a reviewed-style link and different live factors, verify Tcl Plain block syntax, rebuild Python in both modes, and check that changed files or model identity invalidate the saved pair.

The 25-level independent oscillator test invokes the exported Python file as a separate process through both states. It checks full gravity, six directional results, participating mass and raw spectral shear against a Tcl benchmark. The reduced fixture is a software check only.
- The written scripts take the floor weights of NBC 105:2025 Table 5-1.
- A model with wall plates takes site and weight only from the saved run of the same model. Another building is refused.
