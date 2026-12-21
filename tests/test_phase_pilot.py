"""Coverage of overlapping groups and positive committed states."""

import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import phase_pilot as p


def test_count_simultaneous_plateaus_separately_from_ever_zero():
    times = [0, 0.005, 0.01]
    channels = [
        {"object": key, "shear_kN": [-1, 3, -4], "tangent_kN_per_m": values}
        for key, values in (("462", [1, 0, 3]), ("710", [2, -2, 0]))
    ]
    result = p.openings(times, channels)
    assert result["ever_zero"] == 2 and result["max_simultaneous_zero"] == 1
    assert result["ever_negative"] == 1
    assert result["springs"]["462"]["signed_peak_kN"] == -4
    assert result["springs"]["710"]["first_zero_s"] == 0.01


def test_positive_balance_can_hide_bad_classification():
    z = [None, 0.0]
    values = {k: z for k in p.gauges.RESIDUALS}
    values["l2_force_kN"] = [None, 0.008]
    assert p.balance(values, 0.01) == 0.008
    for key in p.gauges.RESIDUALS[:3]:
        with pytest.raises(ValueError):
            p.balance({**values, key: [None, 1]}, 0.01)
    with pytest.raises(ValueError):
        p.balance({**values, "l2_moment_kNm": [None, 0.008]}, 0.01)


def test_same_tags_can_have_a_different_preload():
    ties = {"462": {"node_i": 7, "spring_tag": 8, "spring_gravity": [1, 0.0001, 100]}}
    row = {
        "object": "462",
        "node_i": 7,
        "tag": 8,
        "shear_kN": [1],
        "slip_mm": [0.1],
        "tangent_kN_per_m": [100],
    }
    p.check_preload([row], ties)
    for field in ("shear_kN", "slip_mm", "tangent_kN_per_m"):
        with pytest.raises(ValueError, match="462"):
            p.check_preload([{**row, field: [0]}], ties)


def test_prefix_checks_stop_before_live_tail():
    data = [{"time_s": str(t)} for t in (0, 0.01, 0.02)]
    assert list(p.prefix(iter(data), 0.01)) == data[:2]
    with pytest.raises(ValueError):
        list(p.prefix(iter(data + [{"time_s": "nan"}]), 0.02))


def test_arm_actions_must_belong_to_the_same_instant(tmp_path):
    ties = {
        obj: {"node_i": tag + 1, "tag": tag} for obj, tag in (("463", 10), ("474", 20))
    }
    f = tmp_path / "Joint_Actions.csv"
    f.write_text(
        "time_s,node,element,source,Fx_kN,My_kNm\n"
        "0.01,11,10,AREA:463,55,3\n0.01,21,20,AREA:474,30,15\n"
        "0.02,11,10,AREA:463,5,-10\n0.02,21,20,AREA:474,35,11\n"
    )
    data = p.arm_peaks(tmp_path, [0, 0.01, 0.02], ties)
    assert data["463"] == {"time_s": 0.02, "Fx_kN": 5, "My_kNm": -10}
    f.write_text(f.read_text().replace("0.02,11", "0.01,11"))
    with pytest.raises(ValueError):
        p.arm_peaks(tmp_path, [0, 0.01, 0.02], ties)


def test_released_arm_readback_checks_in_plane_actions_and_retains_vertical_force(
    tmp_path,
):
    ties = {
        obj: {"node_i": tag + 1, "tag": tag} for obj, tag in (("463", 10), ("474", 20))
    }
    actions = tmp_path / "Joint_Actions.csv"
    actions.write_text(
        "time_s,node,element,source,Fx_kN,Fz_kN,My_kNm\n"
        "0.01,11,10,AREA:463,0,33,0\n0.01,21,20,AREA:474,0,39,0\n"
        "0.02,11,10,AREA:463,0,40,0\n0.02,21,20,AREA:474,0,37,0\n"
    )
    result = p.arm_peaks(tmp_path, [0, 0.01, 0.02], ties, released=True)
    assert result["463"] == {"time_s": 0.02, "Fx_kN": 0, "Fz_kN": 40, "My_kNm": 0}
    actions.write_text(actions.read_text().replace("0,40,0", "1,40,0"))
    with pytest.raises(ValueError, match="Unexpected released arm"):
        p.arm_peaks(tmp_path, [0, 0.01, 0.02], ties, released=True)


def test_release_pair_retains_separate_terminal_export_fingerprints(tmp_path):
    root = tmp_path / "phases"
    capture = root / "InvertedCommon/Capture.json"
    capture.parent.mkdir(parents=True)
    capture.write_text('{"scope": {}}')
    cube = tmp_path / "Adaptive_350_ReleasedUpperArm/Cube"
    for axis in ("XY", "YX"):
        folder = cube / axis
        folder.mkdir(parents=True)
        (folder / "Progress.json").write_text(
            json.dumps({"orientation": axis, "status": "GRAVITY"})
        )
        trial = {
            "midpoint": {"released": True, "preload_capture_sha256": p.sha(capture)},
            "bounded_intervals": 350,
            "tolerance": p.DISP,
            "test": p.DUAL,
            "mixed_rhs_limit": p.RHS,
            "free_wall_reaction_component_limit": p.RHS,
            "nominal": p.COMMON,
            "source": {"layout_native.py": "same", "stiffness_conditioning.py": axis},
        }
        (folder / "Trial.json").write_text(json.dumps(trial))
    result = p.released_snapshot(root, cube, {}, {})
    assert [result[axis]["terminal_matrix_source_sha256"] for axis in result] == [
        "XY",
        "YX",
    ]
    trial["source"]["layout_native.py"] = "changed"
    (folder / "Trial.json").write_text(json.dumps(trial))
    with pytest.raises(ValueError, match="Mismatched released-arm trial"):
        p.released_snapshot(root, cube, {}, {})


@pytest.mark.skipif(
    not os.environ.get("M6_PHASE_CUBE"), reason="Private inverted pilots"
)
def test_current_tower_snapshots():
    cube = Path(os.environ["M6_PHASE_CUBE"])
    root = cube.parents[5] / "Joint_Review/Consistency/NodePhases"
    ties = p.phase_incidence.ties(root)
    data = p.snapshot(root, cube, p.read(root / "Interface_ritz.json")["inputs"], ties)
    assert set(data) == {"XY", "YX"}
    assert "4860" in p.render(data, ties)
    for case in data.values():
        assert len(case["springs"]) == 100
        assert case["max_mixed"] <= 0.01
        assert case["peak_residual_kN"] <= 0.01
        assert case["nodes"]["scan_nodes"] == 5062
