"""Solver-free checks of the bounded M6 pilot. [REF tower_steps.py.md]"""

import csv
import math
import os
import sys
from pathlib import Path

import pytest

from tools.kobe_recovery import tower_steps as tower


@pytest.mark.parametrize("inverted", [False, True])
def test_inverted_pilot_uses_its_own_destination(monkeypatch, inverted):
    called = []
    receipt = Path("XY/Native_Assembly_And_Gravity.json")
    args = ["tower_steps", "XY", str(receipt), "1"]
    if inverted:
        args.append("--inverted")
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(
        tower,
        "run",
        lambda axis, receipt, out, *, inverted: called.append(
            (axis, receipt, out, inverted)
        ),
    )
    tower.main()
    expected = "InvertedCommonDynamic1" if inverted else "Dynamic1"
    assert called == [("XY", receipt, tower.ROOT / expected / "XY", inverted)]


def test_rigid_floor_residual_counts_only_owned_components():
    refs = {
        1: {"role": "MASTER", "owned": [0, 1, 5]},
        2: {"role": "FLOOR_SLAVE", "retained": 1, "owned": [2, 3, 4]},
        3: {"role": "FIXED", "owned": []},
    }
    nodes = {
        1: {"xyz": [4, 4, 0], "reaction": [-4, -7, 900, 800, 0, -25]},
        2: {"xyz": [6, 1, 0], "reaction": [4, 7, -0.5, 0.2, 0, -1]},
        3: {"xyz": [4, 4, -1], "reaction": [100] * 6},
    }
    # RZ at the master is -25 - 1 + 2*7 + 3*4 = 0.
    assert tower.residual(nodes, refs) == (6, [0.5, 0.2])
    nodes[2]["reaction"][5] = 1
    assert tower.residual(nodes, refs) == (6, [0.5, 2.0])
    nodes[2]["reaction"][2] = float("nan")
    with pytest.raises(ValueError, match="Nonfinite"):
        tower.residual(nodes, refs)


def test_node_map_distinguishes_equation_zero_from_missing_and_rejects_changes(
    tmp_path,
):
    path = tmp_path / "3_Building.csv"
    path.write_text(
        "node,role,retained,eq_UX,eq_UY,eq_UZ,eq_RX,eq_RY,eq_RZ\n"
        "11,MASTER,,0,1,,,,2\n12,FLOOR_SLAVE,11,,,3,4,5,\n"
    )
    item = {"csv": path.name, "csv_sha256": tower.digest(path)}
    proof = {"phases": [{}, {}, item]}
    refs = tower.references(tmp_path, proof)
    assert refs[11]["owned"] == [0, 1, 5]
    assert refs[12] == {"role": "FLOOR_SLAVE", "retained": 11, "owned": [2, 3, 4]}
    path.write_text(path.read_text().replace("11,,,3", "11,,,7"))
    with pytest.raises(ValueError, match="node map"):
        tower.references(tmp_path, proof)


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def test_damping_rejects_receipt_for_wrong_orientation_or_model(tmp_path):
    folder = tmp_path / "XY"
    folder.mkdir()
    receipt = folder / "Native_Assembly_And_Gravity.json"
    scope = {"layout": "M6", "model_sha256": "model", "orientation": "YX"}
    tower.phases.save(receipt, {"scope": scope})
    with pytest.raises(ValueError, match="Damping receipt"):
        tower.damped_cut.controls(receipt, "model")
    wrong_model = folder / "Other.json"
    tower.phases.save(wrong_model, {"scope": dict(scope, orientation="XY")})
    with pytest.raises(ValueError, match="Damping receipt"):
        tower.damped_cut.controls(wrong_model, "other")


def verify_pilot(folder, saved, preload, refs):
    assert saved["full_record"] is False and saved["changed"] is False
    assert saved["runtime"] == preload["runtime"]
    assert saved["selection"] == preload["selection"]
    assert tower.digest(folder / "Schedule.json") == preload["schedule_sha256"]
    assert saved["gravity"]["gravity_frozen"] is True
    assert saved["gravity"]["support_vertical_reaction_kN"] == pytest.approx(
        preload["gravity"]["support_vertical_reaction_kN"], abs=1e-4
    )
    assert len(set(saved["damping"]["mass_only"])) == 100
    assert saved["damping"]["counts"]["TwoNodeLink"] == 40
    assert saved["damping"]["counts"]["CorotTruss"] == 72
    walls = read_csv(folder / "Wall_Scan.csv")
    openings = read_csv(folder / "Coupling_Scan.csv")
    assert len(saved["rows"]) == len(walls) == len(openings) == 3
    for i, (step, w, c) in enumerate(
        zip(saved["rows"], walls, openings, strict=True), 1
    ):
        assert step == tower.direct.read(folder / f"Step{i}.json")
        assert all(math.isfinite(v) for v in step.values())
        assert step["t"] == float(w["time_s"]) == float(c["time_s"]) == i / 100
        assert 1 <= step["iterations"] <= 24
        assert 0 <= step["norm"] <= tower.DX and 0 <= step["rhs"] <= tower.MIXED
        assert 0 <= step["force_kN"] < 1e-4 and 0 <= step["moment_kNm"] < 1e-3
        assert step["peak_device_kN"] > 0
        assert w["passed"] == c["balanced"] == "True"
        assert (int(w["wall_panels"]), int(w["wall_nodes"]), int(w["vectors"])) == (
            4250,
            4662,
            119000,
        )
        assert (int(c["nodes"]), int(c["openings"]), int(c["elements"])) == (
            1000,
            100,
            900,
        )
        assert int(w["changed_vectors"]) == int(c["changed"]) == int(c["events"]) == 0
    refresh = saved["refresh"]
    assert refresh["time_s"] == 0.03
    assert tower.digest(folder / "Nodes.csv") == saved["nodes_sha256"]
    rows = read_csv(folder / "Nodes.csv")
    assert len(rows) == len(refs) and {int(r["node"]) for r in rows} == refs.keys()
    # Keep unavailable material stresses distinct from observed zero changes.
    for key in tower.nodal_refresh.CHANNELS:
        values = [float(r[key]) for r in rows if r[key] != ""]
        assert len(values) == preload["refresh"]["channels"][key]["nodes"]
        assert values and all(v == 0 for v in values)
        assert refresh["channels"][key] == {
            "nodes": len(values),
            "changed": 0,
            "max": 0,
        }


def verify_pair(root, reference, attempt):
    preload = tower.direct.read(root / reference / "Report.json")
    refs = tower.references(root / reference, preload)
    assert preload["status"] == "SCREEN_COMPLETE"
    assert len(refs) == 20755 and sum(len(v["owned"]) for v in refs.values()) == 74100
    reports = []
    for axis in ("XY", "YX"):
        folder = root / attempt / axis
        pilot = tower.direct.read(folder / "Report.json")
        receipt = (
            root.parents[2]
            / "Fitted_Kobe/Verification"
            / pilot["runtime"]["pyd_sha256"]
            / "Adaptive_3/Cube"
            / axis
            / "Native_Assembly_And_Gravity.json"
        )
        damping = tower.damped_cut.controls(receipt, preload["model_sha256"])
        assert all(pilot["damping"][k] == value for k, value in damping.items())
        assert pilot["axis"] == axis
        assert (
            pilot["motion"]["event"] == "Kobe" and pilot["motion"]["target_soil"] == "C"
        )
        assert pilot["motion"]["runtime_dt_s"] == 0.01
        assert pilot["motion"]["additional_spectral_scale"] == 1.0
        assert pilot["motion"]["opensees_path_unit_factor"] == 9.81
        verify_pilot(folder, pilot, preload, refs)
        reports.append(pilot)
    xy, yx = reports
    assert xy["motion"] == yx["motion"] and xy["driver"] == yx["driver"]
    assert xy["damping"]["receipt"] != yx["damping"]["receipt"]
    assert xy["rows"][-1]["roof_X_mm"] != yx["rows"][-1]["roof_X_mm"]
    return preload["selection"]


@pytest.mark.skipif(not os.getenv("M6_NODAL_ROOT"), reason="Private M6 tower pilots")
def test_private_selected_pilots():
    root = Path(os.environ["M6_NODAL_ROOT"]) / "NodePhases"
    selected = verify_pair(root, "Selected", "Dynamic1")
    assert selected["selected"] == "TwinIn"


@pytest.mark.skipif(
    not os.getenv("M6_INVERTED_ROOT"), reason="Private M6 inverted-V pilots"
)
def test_private_inverted_pilots():
    root = Path(os.environ["M6_INVERTED_ROOT"]) / "NodePhases"
    selected = verify_pair(root, "InvertedCommon", "InvertedCommonDynamic1")
    assert selected["selected"] == "Inverted"
    assert len(selected["beam_paths"]) == 20
