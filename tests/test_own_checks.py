"""[REF docs/source/tests/test_own_checks.py.md]"""
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history import rejected_steps, run_health
from components.nonlinear_time_history.runner_and_gui import _advance_nonlinear_interval
from components.ui import opensees_studio_module as module
from components.ui import opensees_studio_native as native
from components.ui import studio_device_workflow as flow
from components.ui import studio_own_checks as tab
from components.validation import crack_friction_check as crack
from components.validation import own_checks as own


def test_crack_friction_makes_wall_shear_jump():
    smooth, rough = crack.jump(0.0), crack.jump(0.8)
    assert smooth["jump_kN"] < 0.1
    assert rough["jump_kN"] > 500 and rough["strain_width"] < 1e-12
    assert rough["after_kN"] == pytest.approx(crack.jump(0.4)["after_kN"], rel=0.01)


def test_a_lower_crack_friction_gives_a_softer_wall():
    """M45 pier with the bars of the building. The runs of M1 reach a shear angle of 0.07%."""
    low, card = crack.shear_stress(0.5), crack.shear_stress(0.8)
    assert list(low) == [0.0005, 0.001]
    for angle in low:
        assert 0.7 < low[angle] / card[angle] < 0.85
    assert low[0.001] > 5.0                              # above 0.83 root f'c, so no run can show a shear failure by itself


def failing_step(diagnostics):
    """A free joint on a yielding bar. The tolerance lies below rounding, so no attempt can pass."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0.0, 0.0, 0.0)
    ops.node(2, 1.0, 2.0, 3.0)
    ops.fix(1, *[1] * 6)
    ops.fix(2, 0, 1, 1, 1, 1, 1)
    ops.mass(2, *[1.0] * 6)
    ops.uniaxialMaterial("Steel02", 1, 3.7, 1234.5, 0.013, 18.0, 0.925, 0.15)
    ops.element("Truss", 7, 1, 2, 1.0, 1)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 5e4 / 3, 0, 0, 0, 0, 0)
    ops.constraints("Transformation")
    ops.numberer("Plain")
    ops.system("FullGeneral")
    ops.test("NormDispIncr", 1e-16, 2)
    ops.algorithm("Newton")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient", "-noWarnings")
    diagnostics.update(convergence_tolerance=1e-300, convergence_max_iterations=6)
    try:
        with pytest.raises(RuntimeError, match="Nonlinear step failed"):
            _advance_nonlinear_interval(ops, 0.01, 0, 0, None, diagnostics)
    finally:
        ops.wipe()


def test_rejected_attempts_name_the_moving_joint(tmp_path):
    table = tmp_path / "Rejected_Steps.csv"
    failing_step(dict(evidence_output_path=str(tmp_path / "e.json"), capture_equation_correction=True,
                      rejected_steps_path=str(table)))
    rows = [r for r in rejected_steps.read(table) if r["joint"]]
    assert rows and {(r["joint"], r["direction"], r["frame_members"]) for r in rows} == {("2", "X", "7")}
    assert float(rows[0]["share_percent"]) == 100 and float(rows[0]["z_m"]) == 3


def test_a_table_that_cannot_be_written_does_not_change_the_recovery(tmp_path):
    failing_step(dict(evidence_output_path=str(tmp_path / "e.json"), capture_equation_correction=True,
                      rejected_steps_path=str(tmp_path / "missing" / "Rejected_Steps.csv")))
    assert not (tmp_path / "missing").exists()


def saved_run(root, name, duration=5.0, pace=None, **files):
    folder = root / run_health.RUNS / name
    folder.mkdir(parents=True)
    plan = dict(event="Kobe", orientation="XY", level="NONLINEAR_RC", duration_s=duration)
    (folder / "Inputs.json").write_text(json.dumps(dict(layout="M1", plan=plan)))
    for key, value in files.items():
        (folder / f"{key}.json").write_text(json.dumps(value))
    if pace:
        inner = folder / "NONLINEAR_RC" / "case"
        inner.mkdir(parents=True)
        (inner / "Transient_Performance.json").write_text(json.dumps(pace))
    return folder


def test_hours_left_follow_the_last_steps_when_they_are_logged(tmp_path):
    """Steps take longer once the building is damaged, so the average of the whole run would promise too much."""
    from components.nonlinear_time_history import step_performance

    folder = saved_run(tmp_path, "slow", duration=0, pace=dict(
        intervals=4, accepted_rows=5, physical_time_s=.02, target_time_s=10.02, solver_and_recovery_s=9., capture_s=1., csv_s=0., estimated_remaining_s=60))
    (folder / "NONLINEAR_RC/case" / step_performance.NAME).write_text(
        ",".join(step_performance.COLUMNS) + "\n" + "".join(f"{.005 * k:.3f},.005,3,1e-6,3.0,.6\n" for k in range(1, 5)), encoding="utf-8")
    row = run_health.describe(folder, alive=lambda _: True)
    assert row["remaining_hours"] == 2 and row["pace"] == "3.0 iter, 3.6 s"
    assert "hours_left" not in row
    assert run_health.describe(folder, alive=lambda _: False)["remaining_hours"] == ""


def test_transient_cost_excludes_baseline_and_hides_stopped_eta(tmp_path):
    folder = saved_run(tmp_path, "perf", duration=0, pace=dict(
        intervals=4, accepted_rows=6, physical_time_s=.02, target_time_s=40.94,
        solver_and_recovery_s=9., capture_s=.9, csv_s=.1, estimated_remaining_s=7200))
    row = run_health.describe(folder, alive=lambda _: True)
    assert row["s_per_interval"] == 2.5 and row["capture_percent"] == 10
    assert row["accepted_steps"] == 5 and row["remaining_hours"] == 2
    assert run_health.describe(folder, alive=lambda _: False)["remaining_hours"] == ""
    gate = dict(full_record_completed=False, achieved_time_s=.02, full_record_duration_s=40.94)
    done = dict(status="NONLINEAR_RC_PROCESS_FINISHED", summary=dict(cases=[dict(completion_gate=gate)]))
    (folder / "Completed.json").write_text(json.dumps(done))
    assert run_health.describe(folder)["state"] == "SHORT TRIAL"


def test_run_states(tmp_path):
    pace = dict(physical_time_s=2.7, target_time_s=5.0, intervals=270, solver_and_recovery_s=2700, capture_s=0)
    full = saved_run(tmp_path, "full", duration=0, Completed=dict(accepted_s=40.94, energy_balance=dict(max_relative_error=0.002),
                                                                drift_screen=dict(X=dict(ratio=0.01), Y=dict(ratio=0.02))))
    row = run_health.describe(full)
    assert (row["state"], row["energy_error_percent"], row["peak_drift_y_percent"]) == ("FULL RECORD", 0.2, 2.0)
    assert run_health.describe(saved_run(tmp_path, "short", Completed=dict(x=[dict(achieved_time_s=5.0)])))["state"] == "SHORT TRIAL"
    assert run_health.describe(saved_run(tmp_path, "bad", Failed=dict(reason="no", accepted_s=1)))["meaning"] == "no"
    live = saved_run(tmp_path, "live", pace=pace)
    rejected_steps.append(live / "NONLINEAR_RC/case/Rejected_Steps.csv", dict(joint=12, z_m=45.6, wall_members="3 4"))
    now = time.time()
    state = lambda later, alive: run_health.describe(live, now=now + later, alive=lambda _: alive)["state"]
    assert [state(5, True), state(5000, True), state(5, False), state(5, None)] == [
        "ADVANCING", "STUCK ON ONE STEP", "ENDED EARLY", "UNKNOWN"]
    assert "Joint 12 at height 45.6 m moved most in 1 of the last 1" in run_health.describe(live, alive=lambda _: True)["meaning"]
    (live / "NONLINEAR_RC/case/Step_Performance.csv").write_text(
        "time_s,dt_s,iterations,last_correction,solver_s,recording_s\n0.005,0.005,2,1e-6,1.0,0.2\n0.01,0.005,4,1e-6,2.0,0.2\n", encoding="utf-8")
    assert "3.0 iterations per step on average, 4 at most." in run_health.describe(live, alive=lambda _: True)["meaning"]
    assert len(run_health.scan([tmp_path], alive=lambda _: True)) == 4


def test_process_number_must_match_the_run(tmp_path):
    mine = saved_run(tmp_path, f"M1_{os.getpid()}")
    assert run_health.process_alive(mine) is True
    os.utime(mine / "Inputs.json", (1e9, 1e9))
    assert run_health.process_alive(mine) is False
    assert run_health.process_alive(saved_run(tmp_path, "M1_20261222_101112123456")) is None


def test_every_check_has_a_command_and_the_suite_is_covered_once(tmp_path):
    for key in own.CHECKS:
        for command in own.commands(key, [tmp_path], tmp_path):
            files = [a for a in command[2:] if a.endswith(".py")]
            assert all((own.ROOT / f).is_file() for f in files)
            assert files or "-m" in command
    files = [a for c in own.commands("TEST_SUITE", [], tmp_path) for a in c if a.startswith("tests/")]
    assert sorted(files) == sorted(p.relative_to(own.ROOT).as_posix() for p in (own.ROOT / "tests").glob("test_*.py"))


def test_results_are_read_from_the_output():
    text = "FAILED tests/a.py::b - boom\n1 failed, 5 passed, 2 skipped in 3.1s\n"
    assert own.result_line("TEST_SUITE", [text, "4 passed in 1s\n"]) == "1 failed, 9 passed, 2 skipped: tests/a.py::b"
    table = "[RESULT] NBC 105 check: 28 PASS · 2 FAIL\n[RESULT] FAIL Design thickness\n[OUTPUT] x\n"
    assert own.result_line("CODE_TABLE", [table + table]) == "28 PASS · 2 FAIL | 28 PASS · 2 FAIL\nFAIL Design thickness"
    assert own.result_line("CRACK_FRICTION", ["x\n[RESULT] jump 5 kN\n"]) == "jump 5 kN"


def test_a_failing_part_fails_the_check_and_keeps_its_log(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "commands", lambda *_: [[sys.executable, "-c", f"print('part {i}'); raise SystemExit({i})"] for i in (0, 1)])
    out, rows = own.run([], ["BRACES"], out=tmp_path / "new", tell=lambda _: None)
    assert rows[0]["status"] == "FAILED" and "part 0" in (out / "BRACES.log").read_text() and "part 1" in (out / "BRACES.log").read_text()
    assert json.loads((out / "Status.json").read_text())["rows"][0]["status"] == "FAILED"
    with pytest.raises(FileExistsError):
        own.run([], ["BRACES"], out=out)
    for keys in ([], ["NOPE"], ["RUN_HEALTH"]):
        with pytest.raises(ValueError):
            own.run([], keys, out=tmp_path / "other")


def test_all_entry_points_open_the_same_tab(tmp_path, monkeypatch):
    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64, source_edb_sha256="c" * 64,
                           can_launch_analyses=True)
    show = Mock()
    monkeypatch.setattr(flow, "open_workflow", show)
    module._launch_analysis("parent", case, flow.OWN_ACTION)
    show.assert_called_once_with("parent", case, tab=6)
    assert native._ANALYSIS_ACTIONS[flow.OWN_ACTION] == flow.OWN_LABEL
    source = (own.ROOT / "components/nonlinear_time_history/runner_and_gui.py").read_text(encoding="utf-8")
    assert f'self._open_damped_nltha("{flow.OWN_ACTION}")' in source
    command = tab.command([Path("a b")], ["BRACES"], tmp_path / "o")
    assert command[2:] == [str(own.ROOT / "45_MY_OWN_CHECKS.py"), "a b", "--checks", "BRACES", "--out", str(tmp_path / "o")]
    with pytest.raises(ValueError, match="Tick"):
        tab.command([], [], tmp_path)
