"""Fail-closed local checks and optional verification of the two native suites."""

import csv
import json
import math
import os
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from tools.kobe_recovery import coupling_scan, wall_scan
from tools.kobe_recovery import sequence_probe as probe


def case(x=(0.0, -0.5, 0.2), y=(0.0, 0.25, -0.3), dt=0.01):
    return probe.sequence_inputs.Case("Loma Prieta", "XY", dt, "x", "y", "a", "b", x, y)


def test_peak_window_uses_vector_peak_and_both_endpoints():
    # Maximum component at 2, maximum vector at 4. Ignore unpaired tail at 8.
    c = case((0, 0, -6, 0, -5, 0, 0, 0), (0, 0, 0, 0, 4, 0, 0, 0, 20), 0.05)
    assert probe.extent(c, True) == (0, 7)
    first, last = probe.extent(c, False)
    assert (first, last) == (2, 6)
    op = Mock()
    probe.install(op, c, first, last, False)
    for tag, arr in ((11, c.x_g), (12, c.y_g)):
        assert op.timeSeries.call_args_list[tag - 11] == call(
            "Path",
            tag,
            "-dt",
            c.dt_s,
            "-values",
            *arr[2:7],
            "-factor",
            9.81,
            "-useLast",
        )
        assert op.pattern.call_args_list[tag - 11] == call(
            "UniformExcitation", tag, tag - 10, "-accel", tag
        )


def test_empty_diagnostic_is_never_complete():
    with pytest.raises(ValueError):
        probe.extent(case((0,), (0,)), True)


@pytest.fixture
def local(monkeypatch):
    op = Mock()
    op.analyze.return_value = 0
    op.getTime.side_effect = lambda: op.analyze.call_count * 0.01
    op.getLoadFactor.side_effect = lambda tag: (
        9.81 * (case().x_g if tag == 11 else case().y_g)[op.analyze.call_count]
    )
    op.nodeReaction.return_value = [0.0] * 6
    op.nodeDisp.return_value = [0.001] * 6
    monkeypatch.setattr(
        probe, "assembly", lambda *_: (probe.reform.ADJACENT, None, {3967})
    )
    monkeypatch.setattr(probe.inertia.eq, "accepted_norms", Mock())
    monkeypatch.setattr(wall_scan, "WallScan", Mock())
    scanner = wall_scan.WallScan.return_value
    scanner.verify.return_value = {
        "max_stress_change_kPa": 0.0,
        "changed_vectors": 0,
        "wall_nodes": 9,
        "vectors": 112,
        "passed": True,
    }
    return op, scanner


def test_one_refresh_for_each_accepted_time(local, tmp_path):
    op, scanner = local
    op.attach_mock(scanner, "scan")
    report = probe.experiment(op, {}, case(), tmp_path / "test", True)
    assert report["status"] == "LOCAL_CHECK_COMPLETE"
    assert report["verified_steps"] == report["last_knot"] == 2
    assert report["peak_displacement_m"] == 0.001
    calls = [
        s[0]
        for s in op.mock_calls
        if s[0] in {"scan.capture", "reactions", "scan.verify"}
    ]
    assert calls == ["scan.capture", "reactions", "scan.verify"] * 2


@pytest.mark.parametrize("mode", ["rejected", "stress", "residual"])
def test_failed_sample_is_excluded(local, tmp_path, mode):
    op, scanner = local
    if mode == "rejected":
        op.analyze.return_value = -3
        status = "REJECTED"
    elif mode == "stress":
        scanner.verify.return_value.update(
            max_stress_change_kPa=1791.8, changed_vectors=1, passed=False
        )
        status = "WALL_REVIEW"
    else:
        op.nodeReaction.return_value[1] = -55.63
        status = "EQUILIBRIUM_REVIEW"
    result = probe.experiment(op, {}, case(), tmp_path / "test", True)
    assert result["status"] == status
    assert result["verified_steps"] == 0 and result["failed_knot"] == 1
    assert scanner.capture.call_count == int(mode != "rejected")
    op.wipe.assert_called_once()


def test_coupling_jump_preserves_both_snapshots_and_stops(local, monkeypatch, tmp_path):
    op, scanner = local
    monkeypatch.setattr(
        probe, "assembly", lambda *_: (range(100), {"462": 1, "710": 2}, {3967})
    )
    scanner.verify.return_value.update(wall_nodes=132, vectors=2800)
    monkeypatch.setattr(coupling_scan, "inventory", Mock(return_value=range(18)))
    snapshots = Mock(side_effect=["before", "after"])
    monkeypatch.setattr(coupling_scan, "capture", snapshots)
    event = {
        "nodes": 20,
        "elements": 18,
        "openings": 2,
        "balanced": False,
        "events": [{"before": 10, "after": 11}],
    }
    compare = Mock(return_value=event)
    monkeypatch.setattr(coupling_scan, "compare", compare)
    result = probe.experiment(op, {}, case(), tmp_path / "test", False)
    compare.assert_called_once_with("before", "after")
    assert result["status"] == "COUPLING_REVIEW" and result["beam"] == event
    assert result["verified_steps"] == 0 and result["failed_knot"] == 1
    assert result["wall_nodes"] == 132 and result["coupling_elements"] == 18


@pytest.mark.parametrize("mode", ["clock", "scale", "nonfinite", "missing"])
def test_invalid_history_stops_and_preserves_failure(local, tmp_path, mode):
    op, _ = local
    if mode == "clock":
        op.getTime.side_effect = lambda: 0
    elif mode == "scale":
        op.getLoadFactor.side_effect = lambda _: -0.5
    else:
        op.nodeDisp.return_value = [math.nan] * 6 if mode == "nonfinite" else []
    with pytest.raises(ValueError):
        probe.experiment(op, {}, case(), tmp_path / "test", True)
    report = json.loads((tmp_path / "test" / "Report.json").read_bytes())
    assert report["status"] == "INCOMPLETE" and report["verified_steps"] == 0
    assert report["failure"]
    op.wipe.assert_called_once()


@pytest.mark.skipif(
    not os.getenv("M6_SEQUENCE_RESULTS"), reason="Private local diagnostics"
)
@pytest.mark.parametrize("folder,wall,beam", [("Patch", 9, 0), ("Window", 132, 20)])
def test_registered_sequence_evidence(folder, wall, beam):
    root = Path(os.environ["M6_SEQUENCE_RESULTS"]) / folder
    inputs = os.getenv("M6_SOIL_C_RECORDS", probe.sequence_inputs.DEFAULT_ROOT)
    cases = probe.sequence_inputs.load_cases(inputs)
    assert len(cases) == 16
    runtimes = set()
    for index, motion in enumerate(cases):
        path = root / f"{index:02d}_{motion.orientation}"
        result = json.loads((path / "Report.json").read_bytes())
        assert result["input"] == json.loads(json.dumps(motion.metadata()))
        assert result["scope"] == ("local_peak_window" if beam else "node_3967_patch")
        assert result["runtime"]["upstream"] == probe.wall_runtime.REVISION
        runtimes.add(result["runtime"]["pyd_sha256"])
        first, last = probe.extent(motion, folder == "Patch")
        assert (result["first_knot"], result["last_knot"]) == (first, last)
        assert result["status"] == "LOCAL_CHECK_COMPLETE"
        assert result["verified_steps"] == last - first
        assert result["wall_nodes"] == wall and result.get("coupling_nodes", 0) == beam
        assert result["changed_layers"] == result["jump_kPa"] == 0
        assert 0 <= result["force_kN"] <= 1e-4 and 0 <= result["moment_kNm"] <= 1e-3
        assert 0 < result["peak_displacement_m"] < math.inf
        with (path / "Wall_Scan.csv").open(newline="") as stream:
            for step, row in zip(
                range(1, last - first + 1), csv.DictReader(stream), strict=True
            ):
                assert abs(float(row["time_s"]) - step * motion.dt_s) < 1e-8
                assert int(row["vectors"]) == (2800 if beam else 112)
                assert int(row["wall_nodes"]) == wall
                assert row["passed"] == "True" and int(row["changed_vectors"]) == 0
                assert (
                    float(row["max_stress_change_kPa"])
                    == float(row["max_strain_change"])
                    == 0.0
                )
    assert len(runtimes) == 1
