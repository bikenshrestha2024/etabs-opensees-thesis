"""Check P25 Tcl export without running structural analyses."""

import json
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

from components.nbc105 import p25_tcl as pt

DOMAIN = """proc _structure_gravity {{first 0}} {
    section ElasticMembranePlateSection 500000 123.0 0.2 0.6 0.0
    section ElasticMembranePlateSection 500001 456.0 0.2 0.07 0.0
    element ShellMITC4 11 1 2 3 4 500000
    remove element 11
    element ShellMITC4 11 1 2 3 9 500000
    element ShellMITC4 12 4 5 6 7 500001
    element elasticBeamColumn 13 1 2 3 4 5 6 7 8 9
    mass 1 0 0 3 4 5 6
    mass 2 3 3 3 4 5 6
}
proc _loads_gravity {} {
    timeSeries Linear 700005 -factor $dead
    # Self Weight
    pattern Plain 700005 700005 {
        load 1 0 0 -5 0 0 0
    }
}
"""
INPUTS = """set fullWeight {123.0}
set preloadWeight {121.0}
set liveWeight {5.0}
set areas {2.073 2.203}
set weights {40.0 41.0}
"""
MODEL = DOMAIN + DOMAIN.replace("gravity", "sls") + INPUTS
SPEC = {
    "wall_nodes": {11: [1, 2, 3, 9]},
    "dm": {1: [0.0, 1.0], 2: [2.0, 2.0]},
    "delta_kN": {1: 10.0, 2: 20.0},
    "story_added_kN": [5.0, 15.0],
    "full_added_kN": 30.0,
}
RUNTIME = (Path(pt.__file__).parents[1] / "model/portable_linear.tcl").read_text(
    encoding="utf8"
)


def test_plate_only_on_final_face_preserves_other_members_and_mass():
    result = pt._domain(MODEL, SPEC)
    assert result.count("element ShellMITC4 8000011 1 2 3 9 8700000") == 2
    assert "8000011 1 2 3 4" not in result
    assert (
        result.count("section ElasticMembranePlateSection 8700000 2e8 0.3 0.025 0.0")
        == 2
    )
    assert result.count(f"500000 {123.0 * pt.p25.EF} 0.2 {pt.p25.TE} 0.0") == 2
    assert result.count("element ShellMITC4 12 4 5 6 7 500001") == 2
    assert result.count("element elasticBeamColumn 13 1 2 3 4 5 6 7 8 9") == 2
    assert result.count("mass 1 0.0 0.0 4.0 4 5 6") == 2
    assert result.count("mass 2 5.0 5.0 5.0 4 5 6") == 2
    assert result.count("load 2 0.0 0.0 -20.0 0.0 0.0 0.0") == 2
    assert pt._values(result, "preloadWeight") == [151.0]
    assert pt._values(result, "fullWeight") == [153.0]
    assert pt._values(result, "weights") == [45.0, 56.0]
    assert pt._values(result, "liveWeight") == [5.0]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("1 2 3 9", "1 2 3 8"),
        ("mass 1 ", "mass 8 "),
        ("element elasticBeamColumn 13", "element elasticBeamColumn 8000011"),
        ("pattern Plain 700005", "pattern Plain 701005"),
        ("set weights {40.0 41.0}", "set weights {40.0}"),
    ],
)
def test_incomplete_mapping_is_rejected(before, after):
    with pytest.raises(ValueError):
        pt._domain(MODEL.replace(before, after, 1), SPEC)


def test_export_refuses_stale_input_and_overwrite(tmp_path, monkeypatch):
    case = SimpleNamespace(root=tmp_path / "M0")
    case.root.mkdir()
    src = tmp_path / "source.py"
    src.with_suffix(".tcl").write_text(MODEL + RUNTIME, encoding="utf8")
    monkeypatch.setattr(pt.p25, "verified_script", lambda _: src)
    monkeypatch.setattr(pt.p25, "plan", lambda *_: SPEC)
    (case.root / "Plate.json").write_text(json.dumps(SPEC))
    inputs = {
        "fullWeight": 123.0,
        "preloadWeight": 121.0,
        "weights": [40.0, 41.0],
        "liveWeight": 5.0,
        "aw": [2.073, 2.203],
    }
    paired = case.root / "M0.py"
    paired.write_text(
        f"P25_MASS={SPEC['dm']}\nP25_WEIGHT={SPEC['delta_kN']}\nINPUT = {inputs}\n# end\n"
    )
    target = pt.generate(case, tmp_path)
    assert target == pt.generate(case, tmp_path, check=True)
    with pytest.raises(FileExistsError):
        pt.generate(case, tmp_path)
    paired.write_text(paired.read_text().replace("2.073", "1.931"))
    with pytest.raises(ValueError, match="areas"):
        pt.generate(case, tmp_path, check=True)


def test_independent_cqc_outputs(tmp_path):
    tk = pytest.importorskip("tkinter")
    t = tk.Tcl()
    t.eval(pt._recorders(RUNTIME))
    t.setvar("folder", tmp_path.as_posix())
    t.eval("""
    set rho95 {{1.0 0.0} {0.0 1.0}}
    set gamma(X_E0) {1.0 1.0}
    set scales(X_E0) 2.
    """)
    for field in ("global", "nodal"):
        (tmp_path / f"uls_{field}_modes.bin").write_bytes(struct.pack("dd", 3.0, -4.0))
    t.eval("end95 $folder uls 1")
    t.eval("set scales(X_E0) 3.5; end95 $folder uls 1 nodal displacements")
    for field, expected in (("scaled_elements", 10.0), ("displacements", 17.5)):
        (value,) = struct.unpack("d", (tmp_path / f"uls_X_E0_{field}.bin").read_bytes())
        assert value == pytest.approx(expected)
