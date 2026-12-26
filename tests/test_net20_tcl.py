"""Checks for NET20 portable Tcl generation. [REF docs/source/tests/test_net20_tcl.py.md]"""
from pathlib import Path

import pytest

from components.nbc105 import net20_tcl as nt


def test_delta_applied_once_to_each_load_table():
    extra = {5: [0.0, 0.0, 0.32, 0.0, 0.0, 0.0]}
    def loads():
        ns["ops"].pattern("Plain", 700005, 700005)
        for node, values in extra.items():
            ns["ops"].load(node, *values)
        ns["ops"].load(5, 0.0, 0.0, -2.0, 0.0, 0.0, 0.0)
    ns = {"EXTRA": extra, "_loads_gravity": loads}
    assert nt._loads(ns, "_loads_gravity", 1.68)[1].startswith("ops.load(5, ")
    with pytest.raises(ValueError, match="load total"):
        nt._loads(ns, "_loads_gravity", 1.36)


def test_existing_export_refused(tmp_path):
    target = tmp_path / "Tcl20"
    target.mkdir()
    (target / "M1.tcl").write_text("saved")
    with pytest.raises(FileExistsError):
        nt.export(Path("."), tmp_path, "M1")
    assert (target / "M1.tcl").read_text() == "saved"
