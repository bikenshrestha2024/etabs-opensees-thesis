"""Pure M6 truncation checks with synthetic link histories and no building analyses."""

from unittest.mock import Mock

import numpy as np
import pytest

from tools.kobe_recovery import m6_mode_sensitivity as m


def reference():
    return [
        {
            "direction": axis,
            "coefficient_scale": scale,
            "tag": str(1000 + i),
            "dt_s": 0.00125,
            "stiffness": 4.0,
            "Cd": 5471 * scale,
            "force_kN": 10,
            "stroke_mm": 2.0,
            "energy_kNm": 100.0,
        }
        for axis in ("XY", "YX")
        for scale in (0.85, 1.0, 1.15)
        for i in range(40)
    ]


def response(n=96):
    return {
        "duration": 40.94,
        "dt_internal": 0.00125,
        "force": np.full(40, 10.0),
        "piston_travel": np.full(40, 0.002),
        "energy": np.full(40, 100.0),
        "peak_roof": [0.11, 0.22],
        "peak_drift": [0.003, 0.004],
        "q_peak": np.ones(n),
    }


def test_full_matrix_includes_baseline_first_and_uses_selected_coefficients_once():
    groups = m.cases(reference(), list(range(1000, 1040)))
    trials = {name: (name, groups) for name in ("Shared", "Original")}
    calls = []

    def history(modes, record, axis, stiffness, cd, active, *, count, step):
        assert record == "AB" and active is True
        assert stiffness == [4.0] * 40 and step == 0.00125
        calls.append((modes, axis, cd[0], count))
        return response(count)

    rows = m.calculate(trials, "AB", history)
    assert len(rows) == 48 and all(len(r) == len(m.HEADER) == 17 for r in rows)
    assert calls == [
        (variant, axis, 5471 * scale, count)
        for variant in ("Shared", "Original")
        for axis in ("XY", "YX")
        for scale in (0.85, 1.0, 1.15)
        for count in (96, 13, 40, 64)
    ]


def test_metric_units_and_tag_of_maximum_change():
    result = response(13)
    result["force"][8] = 8
    result["piston_travel"][4] = 0.0025
    result["energy"][2] = 103
    row = m.compare(result, reference()[:40], 13)
    assert row == pytest.approx(
        [10, 20, 1008, 2.5, 25, 1004, 103, 3, 1002, 0.11, 0.22, 0.003, 0.004]
    )


@pytest.mark.parametrize(
    ("name", "bad"),
    [
        ("force", [10.0001] * 40),
        ("piston_travel", [0.002] * 39),
        ("energy", [float("nan")] * 40),
        ("q_peak", [1.0] * 64),
        ("duration", 40.93),
        ("dt_internal", 0.0025),
        ("peak_roof", [0.4, -0.1]),
    ],
)
def test_bad_replay_stops_before_truncation(name, bad):
    history = Mock(return_value=response() | {name: bad})
    groups = m.cases(reference(), list(range(1000, 1040)))
    with pytest.raises(ValueError):
        m.calculate({"Shared": ({}, groups)}, {}, history)
    history.assert_called_once()


def test_link_reordering_is_not_a_device_response_change():
    rows = reference()
    rows[0], rows[1] = rows[1], rows[0]
    with pytest.raises(ValueError, match="order"):
        m.cases(rows, list(range(1000, 1040)))


def test_read_only_check_excludes_external_method_and_protects_outputs(
    tmp_path, monkeypatch
):
    solver = tmp_path / "run_coupled_sizing.py"
    solver.write_text("raise RuntimeError('must never be imported')")
    output = tmp_path / "previous.csv"
    output.write_text("prior results")
    with pytest.raises(FileExistsError):
        m.run(tmp_path, solver, tmp_path, output)
    with pytest.raises(ValueError, match="solver"):
        m.run(tmp_path, solver, tmp_path, output, check=True)
    monkeypatch.setattr(m, "METHOD", m.sha(solver))
    monkeypatch.setattr(m, "load_motion", lambda _: ({}, {}))
    monkeypatch.setattr(m, "inputs", lambda *_: {})
    m.run(tmp_path, solver, tmp_path, output, check=True)
    assert output.read_text() == "prior results"
