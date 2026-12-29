"""Regression checks for read-only motion evidence. [REF tools/preview50_queue/README.md]"""

import json
import sys

import pytest

from tools.preview50_queue import motion_audit as audit


def _save(folder, filename, data):
    (folder / filename).write_text(json.dumps(data), encoding="utf8")


def test_record_validates_registered_hash_and_sample_grid(monkeypatch, tmp_path):
    ref = {
        "event": "Gorkha",
        "component": "A",
        "dt": 0.005,
        "duration": 0.015,
        "source_sha256": "a",
    }
    window = {
        "record_sha256": {"A": "a"},
        "start_s": 0.005,
        "end_s": 0.015,
        "duration_s": 0.01,
    }
    record = {
        "status": "SOURCE_REGISTER_MATCH",
        "sha256": "a",
        "dt_s": 0.005,
        "end_time_s": 0.015,
    }
    register = {("Gorkha", "A"): {}}
    monkeypatch.setattr(
        audit.studio, "read_checked_matched", lambda *args: (record, [0, 1, 2, 3])
    )
    samples, receipt = audit._record(tmp_path, ref, window, register)
    assert samples == [1, 2, 3] and receipt["last_index_0"] == 3
    for change in ({"start_s": 0.004}, {"end_s": 0.02}, {"record_sha256": {"A": "b"}}):
        with pytest.raises(ValueError, match="source or interval"):
            audit._record(tmp_path, ref, dict(window, **change), register)
    with pytest.raises(ValueError):
        audit._record(tmp_path, dict(ref, dt=0.001), window, register)


def test_excitation_rejects_swaps_or_scale_changes(tmp_path):
    plan = {"event": "Gorkha", "start_s": 41.785, "duration_s": 7.5, "dt_s": 0.0025}
    config = {
        "pair_id": plan["event"],
        "orientations": ["XY"],
        "scale": 1,
        "record_start_s": 41.785,
        "duration_s": 7.5,
        "dt_s": 0.0025,
        "x_path": "A",
        "y_path": "B",
    }
    methods = {
        "input_source_units": ["g", "g"],
        "conversion_factor_by_unit": {"g": 9.81},
        "source_record_end_time_s": 322.94,
        "orientation": "XY",
        "excitation": "XY",
        "additional_spectral_scale": 1,
    }
    step = {
        "requested_dt_s": 0.0025,
        "applied_dt_s": 0.0025,
        "source_waveform_changed": False,
        "component_bounds_s": {"record_dt_s": 0.005},
    }
    mapping = {
        "orientation": "XY",
        "input_is_preprocessed_matched_record": True,
        "simultaneous_two_horizontal_inputs": True,
        "directions": [1, 2],
        "vertical_dof_3_used": False,
        "common_pair_scale_dimensionless": 1,
        "commands": [
            {
                "dof": i,
                "global_axis": axis,
                "source_component": c,
                "source_path": c,
                "source_units": "g",
                "path_dt_s": 0.005,
                "path_factor_m_s2": 9.81,
                "path_series_tag": i,
                "uniform_excitation_pattern_tag": i,
                "opensees_pattern_command": "ops.pattern('UniformExcitation', patternTag, dof, '-accel', tsTag)",
                "opensees_time_series_command": "ops.timeSeries('Path', tsTag, '-dt', dt, '-values', *values, '-factor', unit_factor * pair_scale)",
            }
            for i, axis, c in ((1, "X", "A"), (2, "Y", "B"))
        ],
    }
    _save(tmp_path, "Ground_Acceleration_Recording_Method.json", methods)
    _save(tmp_path, "NLTHA_Resolved_Integration_Step.json", step)
    name = "OpenSees_Bidirectional_Input_Commands.json"
    _save(tmp_path, name, mapping)
    audit._commands(config, tmp_path, plan, 0.005, 322.94)
    with pytest.raises(ValueError):
        audit._commands(dict(config, scale=1.1), tmp_path, plan, 0.005, 322.94)
    for change in (
        {"source_component": "B"},
        {"dof": 2},
        {"path_factor_m_s2": 1.0},
        {"source_path": "B"},
        {"path_series_tag": 2},
        {"opensees_pattern_command": "-fact 1.25"},
    ):
        x, y = mapping["commands"]
        _save(tmp_path, name, dict(mapping, commands=[dict(x, **change), y]))
        with pytest.raises(ValueError):
            audit._commands(config, tmp_path, plan, 0.005, 322.94)


def test_replay_checks_cutbacks_offsets_counts_and_axes(tmp_path):
    gate = {"achieved_time_s": 0.005, "accepted_states": 4}
    traces = [[0, 1], [1, 0]]
    lines = [
        "0,0,9.81,0",
        "0.00125,2.4525,7.3575,0",
        "0.0025,4.905,4.905,0",
        "0.005,9.81,0,0",
    ]
    for name, (x, y) in audit.HISTORIES.items():
        header = f"time_s,{x.decode()},{y.decode()},other"
        (tmp_path / name).write_text(
            "\n".join([header, *lines]) + "\n", encoding="utf-8-sig"
        )
    assert max(audit._replay(tmp_path, traces, 0.005, gate)) < 1e-12
    with pytest.raises(ValueError, match="Motion mismatch"):
        audit._replay(tmp_path, traces[::-1], 0.005, gate)
    with pytest.raises(ValueError, match="Missing accepted"):
        audit._replay(tmp_path, traces, 0.005, dict(gate, accepted_states=5))
    base = tmp_path / "Base_Motion_Audit.csv"
    base.write_text(
        base.read_text(encoding="utf-8-sig").replace("2.4525", "2.45"), encoding="utf8"
    )
    with pytest.raises(ValueError, match="Ground histories disagree"):
        audit._replay(tmp_path, traces, 0.005, gate)


def test_receipts_are_optional_and_never_overwritten(tmp_path, monkeypatch):
    dest = tmp_path / "Motions"
    rows = [
        {
            "accepted_states": 4,
            "extra_steps": 1,
            "max_abs_X_error_m_s2": 0,
            "max_abs_Y_error_m_s2": 0,
            "trial_f_link": "MISSING",
        }
    ]
    monkeypatch.setattr(audit, "_audit", lambda: (rows, [{"component": "A"}]))
    monkeypatch.setattr(audit, "DEST", dest)
    monkeypatch.setattr(sys, "argv", ["motion_audit"])
    audit._main()
    assert not dest.exists()
    monkeypatch.setattr(sys, "argv", ["motion_audit", "--write"])
    audit._main()
    assert audit.stage._read(dest / "Summary.json")["missing_trial_f_links"] == 1
    with pytest.raises(FileExistsError):
        audit._main()
