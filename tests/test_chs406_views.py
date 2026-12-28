"""Member assignment and output isolation tests. [REF docs/validation/CHS406_VIEWS.md]"""

import json
from types import SimpleNamespace

import pytest

from components.ui import chs406_views as v


def test_trial_identity(tmp_path):
    """Allow in-progress layouts but reject a stale net card. [REF docs/validation/CHS406_VIEWS.md]"""
    trial = tmp_path / "Trial.json"
    data = {
        "wall_trial": {"material": "M45_P28_net"},
        "changes": {101: {"nodes": [1, 5]}},
    }
    assert v._trial(data, trial) is None
    trial.write_text(json.dumps(data | {"reference_full_kN": 1}), encoding="utf-8")
    assert v._trial(data, trial) == v.sha256_file(trial)
    with pytest.raises(ValueError, match="wall_trial"):
        v._trial(data | {"wall_trial": {"material": "M60_P28_net"}}, trial)


def test_no_export_to_original(tmp_path):
    """Guard linear and comparison inputs. [REF docs/validation/CHS406_VIEWS.md]"""
    with pytest.raises(ValueError, match="isolated"):
        v.build(tmp_path / v.chs406.SOURCE)
    assert not (tmp_path / v.chs406.SOURCE).exists()


def test_device_locations(tmp_path):
    """A valid coefficient alone cannot conceal a shifted pin. [REF docs/validation/CHS406_VIEWS.md]"""
    case = SimpleNamespace(root=tmp_path, model_sha256="a", config_sha256="b")
    path = v.review_path(tmp_path, "a")
    path.parent.mkdir(parents=True)
    original = tmp_path / "baseline.json"
    pin = {"source_frame": "712", "node_i": 123, "node_j": 456, "parameters": v.DAMPER}
    review = {
        "identity": {"model_sha256": "a", "config_sha256": "b"},
        "proposed": [pin],
    }
    for f in (path, original):
        f.write_text(json.dumps(review), encoding="utf-8")
    leg = {
        "source_frame": "712",
        "applied_to_studio_assembly": True,
        "nodes": [123, 456],
        "K_kN_m": v.DAMPER["K"],
        "Cd_kN_s_m_alpha": 5200,
        "alpha": 0.4,
    }
    evidence = {"fvd_reference_materials": [leg], "fvd_override_problems": []}
    assert v._check_devices(case, evidence, 1, original) == v.sha256_file(path)
    leg["nodes"][1] = 457
    with pytest.raises(ValueError, match="work points"):
        v._check_devices(case, evidence, 1, original)
    pin["node_j"] = 457
    path.write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(ValueError, match="pinned"):
        v._check_devices(case, evidence, 1, original)


def test_visual_coordinates():
    """A CHS leg follows its actual axis and each wall centres on P28. [REF docs/validation/CHS406_VIEWS.md]"""
    rev = v.rev
    leg = rev.Solid(
        (5, 0, 4), (0.4064, 0.4064, 5), along=(0.6, 0, 0.8), tube_wall=0.01905
    )
    brace = rev.Part("BRACE", "F1", 13, v.SECTION, (leg,))
    wall = rev.Part(
        "WALL",
        "W1",
        1,
        "600",
        tuple(rev.box((6, y, 1.9), (2, 0.286, 3.8)) for y in (-0.157, 0.157)),
    )
    plate = rev.Part("PLATE", "P1", 1, "28", (rev.box((6, 0, 1.9), (2, 0.028, 3.8)),))
    view = v._view_data([brace, wall, plate])
    assert view[0] == ["BRACE", 13, 3.5, 0, 2, 6.5, 0, 6]
    assert view[1][2:] == view[2][2:] == [5, 0, 0, 7, 0, 0, 7, 0, 3.8, 5, 0, 3.8]


def test_ifc_assignment(tmp_path, monkeypatch):
    """Read back both material references and the hollow tube. [REF docs/validation/CHS406_VIEWS.md]"""
    rev = v.rev
    brace = rev.Part(
        "BRACE",
        "F1",
        1,
        v.SECTION,
        (rev.Solid((5, 0, 2), (0.4064, 0.4064, 4), tube_wall=0.01905),),
    )
    leaves = tuple(rev.box((6, y, 1.9), (2, 0.286, 3.8)) for y in (-0.157, 0.157))
    wall = rev.Part("WALL", "W1", 1, "600 incl centre plate", leaves, "777")
    plate = rev.Part(
        "PLATE", "P1", 1, "Steel 28 mm", (rev.box((6, 0, 1.9), (2, 0.028, 3.8)),), "777"
    )
    monkeypatch.setattr(rev, "members", lambda *a, **kw: [brace, wall, plate])
    monkeypatch.setattr(rev, "FIXED_COUNTS", {"WALL": 1, "PLATE": 1})
    monkeypatch.setitem(v.export.COUNTS, "M1", (1, 0))
    case = SimpleNamespace(
        payload={"nodes": {str(i): (i, 0, 0) for i in v.PROJECT_PRIMARY_32}}
    )
    result, _ = v._ifc(case, "M1", tmp_path)
    assert result["counts"]["BRACE"] == 1
    text = (tmp_path / "M1.ifc").read_text(encoding="ascii")
    assert text.count("IFCCIRCLEHOLLOWPROFILEDEF(") == 1
    assert ",0.2032,0.01905);" in text
    assert "IFCMATERIAL('M45')" in text and "IFCMATERIAL('Steel P28')" in text
    assert "R90" not in text and "M60" not in text
    assert len(v.rows(tmp_path / "M1_supports.csv")) == 32


def test_joining_two_midpoints_does_not_allow_other_moves(tmp_path):
    """Collapsing a zero-length joint must preserve every other node. [REF docs/validation/CHS406_VIEWS.md]"""
    foundation = list(v.PROJECT_PRIMARY_32)
    nodes = []
    visible = []
    elements = []
    for tag in foundation:
        nodes.append({"node": tag, "x_m": tag, "y_m": 0, "z_m": 0, "role": "support"})
        visible.append(
            {"tag": tag, "x": tag * 1000, "y": 0, "z": 0, "support": [1] * 6}
        )
    for i in range(100):
        for tag in (1000 + i, 2000 + i):
            nodes.append(
                {"node": tag, "x_m": i, "y_m": 0, "z_m": 5, "role": "coupling"}
            )
        visible.append(
            {"tag": 1000 + i, "x": i * 1000, "y": 0, "z": 5000, "support": [0] * 6}
        )
        elements.append(
            {
                "element": i + 1,
                "node_1": 1000 + i,
                "node_2": 2000 + i,
                "family": "elastic joint",
                "node_3": "",
                "node_4": "",
                "node_5": "",
            }
        )
    elements.append(
        elements[0]
        | {"element": 901, "family": "COUPLING BEAM", "node_1": foundation[0]}
    )
    v.rev.table(tmp_path / "M0_Nodes.csv", nodes)
    v.rev.table(tmp_path / "M0_Elements.csv", elements)
    el = {"tag": 901, "group": "COUPLING BEAM", "nodes": [foundation[0], 1000]}
    project = {"nodes": visible, "elements": [el]}
    evidence = {"physical_support_tags": foundation}
    v._verify_geometry(project, evidence, tmp_path, "M0")
    el["nodes"][1] = 1001
    with pytest.raises(ValueError, match="changed connectivity"):
        v._verify_geometry(project, evidence, tmp_path, "M0")
    visible[0]["x"] += 1
    with pytest.raises(ValueError, match="moved node"):
        v._verify_geometry(project, evidence, tmp_path, "M0")
