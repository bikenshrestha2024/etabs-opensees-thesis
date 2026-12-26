# Export the current net wall model to standalone Tcl

[Code](../../../../components/nbc105/net20_tcl.py) · [Build verification](../../../validation/NET20_TCL.md) · [Tests](../../tests/test_net20_tcl.py.md)

The public function `export(root, study, name)` captures model constructors from the net20_frames domain for one verified run, writes a candidate with the standard Tcl generator, validates four builds in native OpenSees and copies it to `Tcl20/<name>.tcl` only after all checks. It requires the project Conda environment and the pinned native executable. Existing targets are protected.

Run `python -m components.nbc105.net20_tcl ../outputs/Common480_SHS350x16_R84x15_P28 ../outputs/NET20_406` for a new batch. The first folder supplies the pinned topology to the verified domain builder. The current M45, circular steel tubes, net concrete stiffness, centred 28 mm plates, nodal masses and analysis inputs come from the matched trial. The batch writes `Tcl20/Audit.csv`.
