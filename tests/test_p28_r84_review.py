"""R84/R90 comparisons must identify the same steps and changed reinforcement."""

import numpy as np
import pytest

from components.nbc105 import p28_r84_review as r


def test_pair_requires_equal_elapsed_grid():
    a = np.array([0, 0.02, 0.04, 0.06, 0.08])
    assert r.common_count(a, a[:3]) == 3
    for b in (a[1:], a[[0, 1, 3]], a[[0, 1, 1]], a * float("nan"), a[:1]):
        with pytest.raises(ValueError):
            r.common_count(a, b)


def test_design_uses_segments_not_repeated_middle_zones():
    row = {
        "beam": "313",
        "zone": "MIDDLE",
        "top": [4, 20, 1],
        "bottom": [6, 20, 1],
        "hoops": {"hoop_mm": 10, "spacing_mm": 75, "legs": 4},
        "segments": [1, 2],
    }
    left = r.bar_map([row])
    parts = [dict(row, segments=[1]), dict(row, segments=[2])]
    assert left == r.bar_map(parts)
    parts[-1]["bottom"] = [7, 20, 1]
    assert sum(v != left[k] for k, v in r.bar_map(parts).items()) == 1
    with pytest.raises(ValueError):
        r.bar_map([row, *parts])


def test_match_fingerprint_blocks_changed_plan_and_crossed_components():
    a = {
        "plan": {"start_s": 2, "event": "a"},
        "records": [
            {"component": "A", "source_sha256": "aa"},
            {"component": "B", "source_sha256": "bb"},
        ],
    }
    assert r.motion_key(a) == r.motion_key(dict(a, records=a["records"][::-1]))
    assert r.motion_key(a) != r.motion_key(dict(a, plan=dict(a["plan"], start_s=3)))
    assert r.motion_key(a) != r.motion_key(
        dict(
            a,
            records=[
                {"component": "B", "source_sha256": "aa"},
                {"component": "A", "source_sha256": "bb"},
            ],
        )
    )
    with pytest.raises(ValueError):
        r.motion_key(dict(a, records=a["records"][:1]))


def test_truncated_live_record_keeps_complete_lines(tmp_path):
    p = tmp_path / "test.csv"
    p.write_bytes(b"time_s,sample\n0,3\n0.005,5\n0.01,2")
    names, values = r.series(p)
    assert names == ["time_s", "sample"]
    assert values.tolist() == [[0, 3], [0.005, 5]]
    p.write_bytes(b"time_s,sample\n0,3\n0.005,nan\n")
    with pytest.raises(ValueError):
        r.series(p)


def test_cut_uses_shear_and_moment_from_same_sample():
    signals = {
        "v": np.array([[0.0, -30.0], [2.0, 10.0]]),
        "t": np.array([[1.0, 0.0], [15.0, 5.0]]),
    }
    assert r.peak(signals, "v", ["A", "B"], np.array([0.0, 1.0])) == {
        "member": "B",
        "t_s": 0.0,
        "v": -30.0,
        "t": 0.0,
    }


def test_window_receipt_does_not_allow_mixed_run_files(monkeypatch, tmp_path):
    card = {
        "plan": {
            "event": "Chi-Chi",
            "orientation": "XY",
            "limit_state": "ULS",
            "duration_s": 2,
            "start_s": 3,
        }
    }
    gate = {"accepted_states": 3, "requested_duration_s": 2, "achieved_time_s": 2}
    summary = {"completion_gate": gate, "record_start_s": 3}
    monkeypatch.setattr(r, "classify", lambda *_: ("WINDOW", summary))
    monkeypatch.setattr(
        r.history.result_book, "load_run", lambda *_: {"time": [0, 1, 2]}
    )
    monkeypatch.setattr(r.history.demands, "member_rows", lambda *_: [])
    monkeypatch.setattr(
        r.history, "envelope", lambda *_: ([], [{"side": True}, {"side": False}])
    )
    receipt = tmp_path / "Completed.json"
    receipt.write_text(r.json.dumps(card["plan"]))
    result = r.completed(tmp_path, card, 2, {})
    assert (result["status"], result["main_over"], result["side_over"]) == (
        "WINDOW",
        1,
        1,
    )
    with pytest.raises(ValueError):
        r.completed(tmp_path, card, 1.98, {})
    receipt.write_text(r.json.dumps(dict(card["plan"], orientation="YX")))
    with pytest.raises(ValueError):
        r.completed(tmp_path, card, 2, {})


def test_claude_input_directories_cannot_be_report_destinations(tmp_path):
    root = tmp_path / "Common480_SHS350x16_R90x14_P28"
    for name in (root.name, root.name + "_Apex", root.name.replace("R90x14", "R84x15")):
        with pytest.raises(ValueError, match="separate output folder"):
            r.build(root, tmp_path / name / "M1")


def test_full_record_uses_solver_target_from_longer_component():
    cfg = {"dt_s": 0.005, "duration_s": None}
    card = {
        "plan": {"duration_s": 0, "start_s": 0, "dt_s": 0.005},
        "records": [{"dt": 0.005, "duration": 30}, {"dt": 0.005, "duration": 28.25}],
    }
    assert r.clock(card, cfg) == 30
    with pytest.raises(ValueError):
        r.clock(card, dict(cfg, duration_s=2))
    card["plan"].update(duration_s=3.5, start_s=2.125)
    assert r.clock(card, dict(cfg, duration_s=3.5)) == 3.5


def test_long_history_float32_time_is_the_same_step_only():
    t = np.array([100.015, 100.020, 100.025])
    assert abs(float(np.float32(t[1])) - t[1]) > 1e-6
    assert r.endpoint(t, np.float32(t[1])) == 2
    with pytest.raises(ValueError):
        r.endpoint(t[[0, 2]], np.float32(t[1]))
