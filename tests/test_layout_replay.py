"""Portable checks without loading the native module. [REF layout_replay.py.md]"""

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from tools.kobe_recovery import layout_replay as replay


def test_ordered_geometry_and_storey():
    link = {
        "tag": 5,
        "node_i": 1,
        "node_j": 2,
        "nodes": [1, 2],
        "axis": "Y",
        "storey": 13,
    }
    nodes = {"1": [-6, 0, 45.6], "2": [-6, 6, 49.4]}
    (result,) = replay.geometry([link], nodes)
    assert result["solver_tag"] == 5
    assert result["chord_mm"] == pytest.approx(7102.11236)
    for bad in ({"nodes": [2, 1]}, {"axis": "X"}, {"storey": 25}):
        with pytest.raises(ValueError, match="Link"):
            replay.geometry([link | bad], nodes)


def test_only_nominal_links_with_matching_tags_and_metrics():
    link = {"tag": 5, "axis": "Y", "bay": "A-23", "storey": 13}
    row = {k: str(v) for k, v in link.items()} | {
        "Cd": "5471",
        "scale": "1.0",
        "force_kN": "20",
        "piston_mm": "1",
        "speed_m_s": "0.1",
        "work_kJ": "200",
    }
    peaks = tuple(np.array([v]) for v in (20, 1, 0.1, 200))
    source = row | {"scale": "source", "Cd": "6283"}
    assert replay.check_table([source, row], [link], [5471], peaks)["force_kN"] == 0
    for bad in (
        [source],
        [row, row],
        [row | {"tag": "6"}],
        [row | {"work_kJ": "nan"}],
        [row | {"Cd": "6283"}],
    ):
        with pytest.raises(ValueError):
            replay.check_table(bad, [link], [5471], peaks)


def test_work_removes_change_of_stored_energy():
    t = np.array([0.0, 1.0, 2.0])
    f = np.array([[0.0], [1.0], [2.0]])
    values = replay.compare(t, f, np.ones_like(f), f, np.array([1.0]), f, 2.0)
    assert values["terminal_kJ"][0] == 2.0
    assert values["spring_change_kJ"][0] == 1.0
    assert values["native_work_kJ"][0] == 1.0
    assert values["work_error_pct"][0] == 0.0


def test_signed_peak_normalization_detects_reversal_even_at_equal_peaks():
    t = np.array([0.0, 1.0, 2.0])
    f = np.array([[0.0], [2.0], [-1.0]])
    native = f.copy()
    native[1] = -2.0
    values = replay.compare(t, f, f, f, np.array([1.0]), native, 2.0)
    assert values["ref_peak_kN"][0] == values["native_peak_kN"][0]
    assert values["error_at_s"][0] == 1.0
    assert values["signed_error_kN"][0] == -4
    assert values["force_history_error_pct"][0] == 200.0
    assert values["piston_history_error_pct"][0] == 200.0
    with pytest.raises(ValueError, match="grid"):
        replay.compare(t[::-1], f, f, f, np.array([1.0]), native, 2.0)


def test_refinement_checks_only_shared_knots_and_reports_worsening():
    ref = np.zeros((3, 2))
    fine = np.array([[0.0, 0.0], [9.0, 9.0], [0.1, 0.4]])
    result = replay.refinement(np.array([0.2, 0.25]), fine, ref)
    assert result == {
        "links_improved": 1,
        "max_coarse_error_kN": 0.25,
        "max_fine_error_kN": 0.4,
    }
    with pytest.raises(ValueError, match="grid"):
        replay.refinement(np.array([0.2, 0.25]), fine[:-1], ref)


def test_requires_complete_pair_before_creating_output(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["layout_replay", "--layout", "M2"])
    with pytest.raises(ValueError, match="receipts"):
        replay.main()
    assert not (tmp_path / "Layouts_Study" / "Replay").exists()


def test_existing_result_protected(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["layout_replay", "--layout", "M4"])
    for axis in ("XY", "YX"):
        folder = tmp_path / "Layouts_Study" / "Runs" / f"M4_Kobe_{axis}"
        folder.mkdir(parents=True)
        (folder / "Complete.json").write_text("{}", encoding="utf-8")
    target = tmp_path / "Layouts_Study" / "Replay" / "M4"
    target.mkdir(parents=True)
    with pytest.raises(ValueError, match="already exists"):
        replay.main()
    assert not list(target.iterdir())


@pytest.mark.parametrize("fail", [False, True])
def test_replay_drives_total_motion_and_wipes_domain(tmp_path, monkeypatch, fail):
    t = np.arange(5) * replay.STEP
    u = t[:, None] * 2
    v = t[:, None] * 3
    f = t[:, None] * 4
    links = [
        {
            "tag": 1,
            "axis": "X",
            "node_i": 1,
            "node_j": 2,
            "bay": "3-FG",
            "storey": 13,
            "parameters": {"alpha": 0.4, "Cd": 6283},
        }
    ]
    calls = []
    checks = []
    screen = SimpleNamespace(
        ROOT=tmp_path,
        K=100.0,
        configuration=lambda links, scale: [5471.0],
        case_id=lambda *_: "M2_Kobe_XY",
        identity=lambda *_: {"event": "Kobe"},
        sha=lambda *_: "hash",
        validate=lambda folder, identity: checks.append(identity),
    )
    monkeypatch.setattr(
        replay, "reconstruct", lambda *_: (t, u, v, f, np.array([1.0]), {})
    )

    def driver(op, geo, cards, times, disp, vel, clock):
        s = 2 if len(times) == 3 else 1
        assert cards == [{"K": 100.0, "Cd": 5471.0, "alpha": 0.4}]
        np.testing.assert_array_equal(clock, t[::s])
        np.testing.assert_array_equal(disp, u[::s])
        np.testing.assert_array_equal(vel, v[::s])
        if fail:
            raise ValueError("Native step")
        return vel, f[::s] * (1 + 0.01 * s), [0, 0]

    monkeypatch.setattr(replay.clock, "replay", driver)
    op = SimpleNamespace(wipe=lambda: calls.append("wipe"))
    args = (screen, op, "M2", SimpleNamespace(orientation="XY"), {}, links, [])
    if fail:
        with pytest.raises(ValueError, match="Native step"):
            replay.case(*args)
        assert calls == ["wipe"]
        return
    case, rows = replay.case(*args)
    assert calls == ["wipe", "wipe"]
    assert checks == [{"event": "Kobe"}] * 2
    assert [r["dt_s"] for r in rows] == [0.0025, 0.00125]
    assert case["fine"]["max_force_history_error_pct"] == pytest.approx(1)
    assert case["common_knots"]["links_improved"] == 1
