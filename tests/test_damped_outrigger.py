import json
import math
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from components.model import beam_axial_release
from components.nonlinear_time_history import damped_outrigger as d
from components.ui import studio_damped_nltha as ui
from components.ui import studio_device_workflow as workflow


@pytest.mark.parametrize("mode,reason", [("TEMPLATE", "designed P36"), ("DESIGNED", "No matched P36")])
def test_depth650_refuses_missing_design_before_coupling_or_history(tmp_path, monkeypatch, mode, reason):
    from components.nbc105 import reinforcement_design as rd
    from components.nonlinear_time_history import pardiso_system

    case = SimpleNamespace(root=tmp_path, model_path=tmp_path / "model.json",
                           config_path=tmp_path / "config.json", model_sha256="current")
    case.config_path.write_text(json.dumps(dict(member_scope=dict(study="Depth650_4000"))))
    case.model_path.write_text(json.dumps(dict(shells=[dict(properties=dict(steel_plate_m=.036))],
                                                frames=[dict(properties=dict(section="Beam 650*1050"))])))
    monkeypatch.setattr(pardiso_system, "library", lambda: None)
    monkeypatch.setattr(rd, "run", lambda *_: pytest.fail("Automatic design is not the common schedule"))
    monkeypatch.setattr(d, "coupling_demand", lambda *_: pytest.fail("No solve expected"))
    records = [dict(dt=.02, duration=39.96, source="A"), dict(dt=.02, duration=39.96, source="B")]
    plan = d.make_plan(event="Northridge", orientation="XY", limit_state="ULS", level="NONLINEAR_RC",
                       reinforcement=mode, duration_s=.02)
    with pytest.raises(ValueError, match=reason):
        d.run_nonlinear_rc(case, plan, [], records, tmp_path)


def test_depth650_requires_matching_fe550_and_p36_schedule():
    case = SimpleNamespace(model_sha256="current", config_sha256="config")
    example = dict(model_sha256="current", config_sha256="config", steel_fy_MPa=550,
                   beams=[{}], columns=[{}], coupling_beams=[{}]*100)
    for update in (dict(config_sha256="old"), dict(model_sha256="old"), dict(steel_fy_MPa=500),
                   dict(beams=[]), dict(columns=[]), dict(coupling_beams=[])):
        with pytest.raises(ValueError, match="full Fe550 schedule"):
            d._depth650_boundaries(case, {}, dict(example, **update))
    with pytest.raises(ValueError, match="one assignment to each pier"):
        d._depth650_boundaries(case, {}, example)


class Solver:
    """Record algorithm changes and fail the listed (algorithm, dt) attempts."""

    def __init__(self, fail=()):
        self.fail, self.set, self.time = list(fail), [], 0.0

    def algorithm(self, *args):
        self.set.append(args)

    def analyze(self, _n, dt):
        key = (self.set[-1][0], round(dt, 6))
        if key in self.fail:
            self.fail.remove(key)
            return -3
        self.time += dt
        return 0

    def testIter(self):
        return 2

    def getTime(self):
        return self.time


def test_auto_uses_krylov_with_devices_and_a_kept_factorization_without():
    assert d.solver_method("AUTO", [1]) == "KRYLOV"
    assert d.solver_method("AUTO", []) == "FACTOR_ONCE"
    assert d.solver_method("NEWTON", [1]) == "NEWTON"


def test_kept_factorization_is_formed_once_and_refreshed_after_a_rejection():
    ops = Solver()
    stepper = d.Stepper(ops, "FACTOR_ONCE", .01)
    for _ in range(5):
        stepper.step()
    assert ops.set == [("ModifiedNewton", "-factorOnce")]
    ops.fail = [("ModifiedNewton", .01)]
    stepper.step()
    assert ops.set == [("ModifiedNewton", "-factorOnce")] * 2
    assert stepper.refreshes == 1 and stepper.subdivisions == 0


def test_halved_steps_never_reuse_the_full_step_factorization():
    ops = Solver([("ModifiedNewton", .01), ("KrylovNewton", .01), ("Newton", .01)])
    stepper = d.Stepper(ops, "FACTOR_ONCE", .01)
    stepper.step()
    stepper.step()
    assert stepper.subdivisions == 1
    assert ops.time == pytest.approx(.02)
    # One factorization for the rejected step, one at the half step, one back at the full step.
    assert [a[0] for a in ops.set].count("ModifiedNewton") == 3


def test_a_step_that_never_converges_stops_the_run():
    ops = Solver()
    ops.analyze = lambda *_: -3
    with pytest.raises(RuntimeError, match="No convergence"):
        d.Stepper(ops, "KRYLOV", .01).step()


@pytest.mark.parametrize("bad", [dict(orientation="X"), dict(limit_state="SLE"), dict(method="LINEAR"),
                                 dict(damping_percent=6), dict(tolerance=1e-3), dict(tolerance=2e-6), dict(host_policy="HALF"),
                                 dict(level="FULL"), dict(beam_core="PARTIAL"),
                                 dict(level="NONLINEAR_RC", column_core="UNCONFINED")])
def test_plan_refuses_invalid_choices(bad):
    with pytest.raises(ValueError):
        d.make_plan(**{**dict(event="Kobe", orientation="XY", limit_state="ULS"), **bad})


def test_clock_runs_the_longer_component_and_limits_the_step():
    a, b = dict(duration=40.0, dt=.01), dict(duration=40.94, dt=.005)
    dt, steps, end, full = d.analysis_clock(a, b)
    assert (dt, steps, full) == (.005, 8188, 40.94) and math.isclose(end, full)
    with pytest.raises(ValueError, match="time step"):
        d.analysis_clock(a, b, dt_s=.01)


def _payload():
    return dict(frames=[dict(object="B1", category="BEAM", nodes=[1, 2]), dict(object="D1", category="BRACE", nodes=[2, 3]),
                        dict(object="D2", category="BRACE", nodes=[3, 4])])


def test_replace_removes_only_the_host_braces_and_retain_removes_none(monkeypatch):
    from components.sections import devices as sections

    made = []
    monkeypatch.setattr(sections, "define_fvd_material", lambda ops, **k: made.append(("material", k["Cd"])))
    monkeypatch.setattr(sections, "add_fvd_link", lambda ops, **k: made.append(("link", k["element_tag"])))
    row = dict(tag=710001, source_frame="D1", node_i=2, node_j=9, parameters=dict(K=1e5, Cd=5200, alpha=.4))
    removed = []
    base = d.FRAME_SOLVER_TAG_BASE
    ops = SimpleNamespace(getEleTags=lambda: [base, base + 1, base + 2], remove=lambda kind, tag: removed.append(tag))
    assert d.install_devices(ops, _payload(), [row], "REPLACE") == [base + 1] == removed
    assert made == [("material", 5200), ("link", 710001)]
    removed.clear()
    assert d.install_devices(ops, _payload(), [row], "RETAIN") == [] == removed
    with pytest.raises(ValueError, match="not a brace"):
        d.host_element_tags(_payload(), [dict(row, source_frame="B1")])
    with pytest.raises(ValueError, match="Missing host"):
        d.host_element_tags(_payload(), [dict(row, source_frame="D9")])
    ops.getEleTags = lambda: [base]
    with pytest.raises(ValueError, match="not in the assembled"):
        d.install_devices(ops, _payload(), [row], "REPLACE")


OPTIONS = dict(limit_state="ULS", duration_s=.3, cd=5200.0)


def test_form_jobs_use_the_public_command(tmp_path, monkeypatch):
    from components.nonlinear_time_history import batch_execution

    monkeypatch.setattr(batch_execution, "use_fast_cores", lambda pid: [])
    jobs = ui.make_jobs([("M2", tmp_path, "abc")], ["Kobe", "Gorkha"], ("XY", "YX"), OPTIONS)
    assert [(j["plan"]["event"], j["plan"]["orientation"]) for j in jobs] == [
        ("Kobe", "XY"), ("Kobe", "YX"), ("Gorkha", "XY"), ("Gorkha", "YX")]
    command = ui.job_command(jobs[1])
    seen = {}

    def run(export, plan, *, expected_model_sha256):
        seen.update(export=export, plan=plan, sha=expected_model_sha256)
        return tmp_path, dict(status="OK")

    original, d.run = d.run, run
    try:
        assert d.main(command[4:]) == 0
    finally:
        d.run = original
    assert seen == dict(export=tmp_path, plan=jobs[1]["plan"], sha="abc")
    with pytest.raises(ValueError, match="at least one"):
        ui.make_jobs([("M2", tmp_path, "abc")], [], ("XY",), OPTIONS)


class Process:
    pid = 1

    def __init__(self):
        self.returncode = None

    def poll(self):
        return self.returncode

    def terminate(self):
        self.returncode = 1

    def wait(self, timeout):
        return self.returncode


def test_queue_respects_workers_and_stop_marks_partial_runs(tmp_path, monkeypatch):
    from components.nonlinear_time_history import batch_execution
    from components.ui import opensees_studio_case

    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: root)
    monkeypatch.setattr(workflow, "_receipt", lambda root: tmp_path / "links/review.json")
    monkeypatch.setattr(ui.shutil, "disk_usage", lambda root: SimpleNamespace(free=20 * 2**30))
    monkeypatch.setattr(batch_execution, "_memory_sample", lambda pids: (2**40, [2**30] * len(pids)))
    queue = ui.Queue(popen=lambda *a, **k: Process())
    queue.add(ui.make_jobs([("M2", tmp_path, "abc")], ["A", "B", "C"], ("XY",), OPTIONS), 2)
    for _ in range(4):
        queue.pump()
    assert (len(queue.active), len(queue.waiting)) == (2, 1)
    queue.active[0]["process"].returncode = 0
    queue.pump()
    assert (len(queue.active), len(queue.waiting), len(queue.finished)) == (2, 0, 1)
    out = tmp_path / "run"
    out.mkdir()
    (out / "Progress.json").write_text(json.dumps(dict(status="RUNNING", accepted_s=.1)))
    queue.active[0]["log"].write_text(f"[OUTPUT] {out}\n")
    queue.stop()
    assert not queue.active and json.loads((out / "Failed.json").read_text())["status"] == "STOPPED BY USER"
    assert json.loads((out / "Failed.json").read_text())["accepted_s"] == .1


def test_low_memory_holds_the_second_worker(tmp_path, monkeypatch):
    from components.nonlinear_time_history import batch_execution

    monkeypatch.setattr(batch_execution, "_memory_sample", lambda pids: (2**30, [2**29] * len(pids)))
    queue = ui.Queue()
    queue.add(ui.make_jobs([("M2", tmp_path, "abc")], ["A", "B"], ("XY",), OPTIONS), 4)
    queue.active = [dict(queue.waiting.pop(0), process=Process())]
    queue.pump()
    assert len(queue.waiting) == 1


def test_all_nonlinear_choice_covers_every_layout_and_skips_finished_or_running_records(tmp_path, monkeypatch):
    choice = ui.ALL_NONLINEAR
    options = dict(limit_state="ULS", duration_s=float(choice["Seconds (0 = full)"]), level=ui.LEVEL_TEXT[choice["Model"]],
                   reinforcement=choice["Steel"], braces=choice["Steel braces"], host_policy=choice["Host braces"],
                   column_core=choice["Column core"], beam_core=choice["Beam core"], coupling_beams=choice["Coupling beams"],
                   wall_boundaries=choice["Wall ends"])
    names = [f"M{i}" for i in range(7)]
    jobs = ui.make_jobs([(n, tmp_path / n, n) for n in names], ["Kobe"], ("XY", "YX"), options)
    assert len(jobs) == 14 and {j["plan"]["level"] for j in jobs} == {"NONLINEAR_RC"} and jobs[-1]["plan"]["cd"] is None
    runs = {}
    monkeypatch.setattr(ui, "_current_inputs", lambda *a: dict(config_sha256="cfg", design_hash="bars"))
    for name, ended, status, level in (("M1", "Completed.json", "COMPLETED_FULL_RECORD", "NONLINEAR_RC"),
                                       ("M2", "Failed.json", "FAILED", "NONLINEAR_RC"), ("M6", "Progress.json", "RUNNING", "NONLINEAR_RC"),
                                       ("M5", "Completed.json", "COMPLETED_FULL_RECORD", "ELASTIC_TOWER")):
        folder = tmp_path / name / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER" / "run_1"
        folder.mkdir(parents=True)
        card = dict(plan=dict(next(j["plan"] for j in jobs if j["name"] == name), level=level), layout=name, model_sha256=name)
        result = dict(status=status, accepted_s=40.94 if status == "COMPLETED_FULL_RECORD" else 2.5)
        card["config_sha256"] = "cfg"
        (folder / "Inputs.json").write_text(json.dumps(card))
        (folder / "Nonlinear_RC_Config.json").write_text(json.dumps(dict(expected_reinforcement_sha256="bars")))
        (folder / ended).write_text(json.dumps(result))
        runs[name] = dict(folder=folder, card=card, result=result)
    left = [(j["name"], j["plan"]["orientation"]) for j in ui.still_needed(jobs, alive=lambda _: True)]
    assert len(left) == 12 and ("M1", "XY") not in left and ("M6", "XY") not in left and {("M2", "XY"), ("M5", "XY"), ("M6", "YX")} <= set(left)
    assert len(ui.still_needed(jobs, alive=lambda _: False)) == 13
    text = ui.coverage_line(names, list(runs.items()), alive=lambda _: True)
    assert text.startswith("Fully nonlinear full records: 1 of 14. Layouts with one direction finished: 1 of 7.") and "M1 XY" not in text
    assert "9.3.2.3(c)" in text
    for part in ("M2 XY 2.50 s,", "M5 XY no run", "M6 XY 2.50 s running", "M6 YX no run"):
        assert part in text


def test_columns_fill_a_wide_window_and_keep_their_width_in_a_narrow_one():
    """A narrow window scrolls sideways. It must not squeeze the columns until the numbers are cut."""
    natural = list(ui.COLUMNS.values())
    assert ui.column_widths(natural, sum(natural) - 300) == natural
    wide = ui.column_widths(natural, sum(natural) + 230)
    assert sum(wide) == sum(natural) + 230 and all(a >= b for a, b in zip(wide, natural, strict=True))


def test_scan_once_per_model_and_remove_duplicate_full_jobs(tmp_path, monkeypatch):
    jobs = ui.make_jobs([("M6", tmp_path, "a")], ["Kobe", "Kobe", "Landers"], ("XY", "YX"),
                        dict(level="NONLINEAR_RC", limit_state="ULS"))
    scans = []
    monkeypatch.setattr(d, "saved_runs", lambda *k: scans.append(k) or [])
    assert ui.still_needed(jobs) == jobs[:2] + jobs[4:]
    assert len(scans) == 1
    trial = dict(jobs[0], plan=dict(jobs[0]["plan"], duration_s=.1))
    assert ui.still_needed([trial, trial]) == [trial, trial]


def test_a_changed_sizing_receipt_must_not_skip_a_full_record(tmp_path, monkeypatch):
    jobs = ui.make_jobs([("M6", tmp_path, "a")], ["Kobe"], ("XY",), dict(level="NONLINEAR_RC", limit_state="ULS"))
    card = dict(plan=jobs[0]["plan"], config_sha256="config", sizing_sha256="old", records=[])
    saved = dict(card=card, folder=tmp_path, result=dict(status="COMPLETED_FULL_RECORD"))
    monkeypatch.setattr(d, "saved_runs", lambda *a: [saved])
    monkeypatch.setattr(ui, "_current_inputs", lambda *a: dict(config_sha256="config", sizing_sha256="new", records=[]),
                        raising=False)
    assert ui.still_needed(jobs) == jobs
    card["sizing_sha256"] = "new"
    assert not ui.still_needed(jobs)
    del card["config_sha256"]
    assert ui.still_needed(jobs) == jobs


def test_result_row_separates_partial_and_stalled_runs(tmp_path):
    plan = d.make_plan(event="Kobe", orientation="XY", limit_state="SLS")
    saved = dict(folder=tmp_path, card=dict(plan=plan), result=dict(
        status="COMPLETED_TRUNCATED_TRIAL", accepted_s=.3, record_s=40.94, base_shear_peak_kN=dict(X=1000.4, Y=5),
        drift_screen=dict(X=dict(ratio=.001, storey=5, screen="PARTIAL_RECORD"), Y=dict(ratio=.002, storey=9, screen="PARTIAL_RECORD")), device_peaks=[dict(force_kN=12, stroke_mm=.5)]))
    row = dict(zip(ui.COLUMNS, ui.result_row("M2", saved), strict=True))
    assert row["Status"] == "Trial (partial)" and row["Drift Y %"] == "0.2000" and row["Limit %"] == "0.6"
    assert row["Vx kN"] == "1,000" and row["Time s"] == "0.30 / 40.94" and row["Left h"] == ""
    progress = tmp_path / "Progress.json"
    progress.write_text("{}")
    saved["result"] = dict(status="RUNNING", accepted_s=1, target_s=2, remaining_hours=.5)
    assert ui.result_row("M2", saved, now=progress.stat().st_mtime + 1)[4] == "RUNNING"
    assert ui.result_row("M2", saved, now=progress.stat().st_mtime + 1e4)[4] == "NO RECENT UPDATE"
    # A nonlinear RC run reports its time in its own folder. A stopped process must not look like a starting one.
    inner = tmp_path / "NONLINEAR_RC" / "Kobe"
    inner.mkdir(parents=True)
    (inner / "Transient_Performance.json").write_text('{"physical_time_s": 2.68, "target_time_s": 40.94}')
    saved["result"] = {}
    from components.nonlinear_time_history import step_performance
    steps = ["0.005,0.005,2,1e-6,1.0,0.2"] + [f"{2.18 + .005 * k:.3f},0.005,4,1e-6,3.4,0.2" for k in range(1, 101)]
    (inner / step_performance.NAME).write_text("\n".join([",".join(step_performance.COLUMNS), *steps]) + "\n")
    shown = dict(zip(ui.COLUMNS, ui.result_row("M2", saved, alive=lambda folder: True), strict=True))
    assert shown["Pace"] == "4.0 iter, 3.6 s", "the pace of the last steps, not of the whole run"
    assert float(shown["Left h"]) == pytest.approx((40.94 - 2.68) / .005 * 3.6 / 3600, abs=.01)
    row = lambda alive: ui.result_row("M2", saved, alive=lambda folder: alive)[4:6]
    assert row(True) == ("RUNNING", "2.68 / 40.94") and row(False) == ("Ended early", "2.68 / 40.94")


HISTORY = "time_s,element_tag,source_frame,device_kind,relative_displacement_m,relative_velocity_m_s,signed_force_kN\n"


def test_damper_columns_are_filled_for_nonlinear_runs(tmp_path):
    """The force and stroke cells of fully nonlinear M2, M4 and M6 runs were blank, because only the elastic tower saved them."""
    plan = dict(d.make_plan(event="Kobe", orientation="XY", limit_state="ULS"), level="NONLINEAR_RC")
    case = tmp_path / "NONLINEAR_RC" / "XY"
    case.mkdir(parents=True)
    saved = dict(folder=tmp_path, card=dict(plan=plan), result=dict(status="COMPLETED_FULL_RECORD", devices=2, accepted_s=2, record_s=2))
    cells = lambda: tuple(dict(zip(ui.COLUMNS, ui.result_row("M6", saved), strict=True))[c] for c in ("FVD kN", "Stroke mm"))
    assert cells() == ("", ""), "nothing saved yet"
    history = case / "Device_Accepted_Step_History.csv"
    history.write_text(HISTORY + "1.0,1,a,FVD,-0.0021,0.1,1200.4\n1.0,2,b,FVD,0.001,0.1,-1683\n1.0,3,c,BRB,0.9,0.1,9999\n", encoding="utf-8")
    assert cells() == ("1,683", "2.10"), "a run that is going on or stopped early has only the history"
    with history.open("a", encoding="utf-8") as stream:
        stream.write("1.5,1,a,FVD,0.0035,0.1,-1700\n1.5,2,b,FVD,0.0")
    assert cells() == ("1,700", "3.50"), "new complete lines count, a half-written line does not"
    (case / "Device_Demand_Summary.csv").write_text(
        "element_tag,device_kind,peak_force_kN,peak_velocity_m_s,peak_displacement_m\n1,FVD,1852.2,0.08,0.0209\n", encoding="utf-8")
    assert cells() == ("1,852", "20.90"), "a finished run has the summary"
    saved["result"]["devices"] = 0
    assert cells() == ("no FVD", "no FVD"), "M0, M1, M3 and M5 have no dampers, so the cell says so"


def test_coupling_demand_solves_and_saves_when_no_current_file_exists(tmp_path, monkeypatch):
    """A layout without a saved demand must reach the real solver signature, then reuse the file."""
    from types import SimpleNamespace
    from unittest.mock import create_autospec

    from components.model import lintel_beam_hinge, lintel_demand_opensees
    from components.nonlinear_time_history import damped_outrigger as runner

    size = dict(ln_m=2., depth_m=1.5, tw_m=.6, fck_mpa=45.)
    solver = create_autospec(lintel_demand_opensees.run_lintel_demand, return_value=dict(lintels={}, geometry=size))
    monkeypatch.setattr(lintel_demand_opensees, "lintel_geometry", lambda payload, objects: size)
    monkeypatch.setattr(lintel_demand_opensees, "run_lintel_demand", solver)
    monkeypatch.setattr(lintel_beam_hinge, "validate_modal_demand", lambda *args, **kwargs: None)
    monkeypatch.setattr(runner, "runs_folder", lambda root: tmp_path)
    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64, payload={})
    path = runner.coupling_demand(case, "SLS")
    assert path.is_file() and runner.coupling_demand(case, "SLS") == path
    solver.assert_called_once()
    assert solver.call_args.kwargs["basis"] == runner.HINGE_BASIS


def _saved_plans(tmp_path):
    return ui.make_jobs([("M2", tmp_path / "M2", "abc")], ["Kobe"], ("XY", "YX"),
                        dict(limit_state="ULS", level="NONLINEAR_RC", dt_s=.005, tolerance=1e-6, cd=5200.0))


def test_each_model_level_has_its_own_tolerance_and_time_step():
    def pick(**choice):
        plan = d.make_plan(event="Kobe", orientation="XY", limit_state="ULS", **choice)
        return plan["tolerance"], plan["dt_s"]

    assert pick() == (1e-7, None) and pick(level="NONLINEAR_RC") == (1e-5, 0.005)
    assert pick(level="NONLINEAR_RC", tolerance=1e-7, dt_s=0.01) == (1e-7, 0.01)
    assert (float(ui.ALL_NONLINEAR["Tolerance m"]), float(ui.ALL_NONLINEAR["Time step s"])) == (1e-5, 0.005)


def test_command_carries_hinge_tolerance_step_and_damper_size(tmp_path):
    job = _saved_plans(tmp_path)[0]
    assert job["plan"]["hinge_stiffness"] == d.HINGE_START == 20.0
    command = ui.job_command(job)
    for name, value in (("--hinge-stiffness", "20.0"), ("--dt", "0.005"), ("--tolerance", "1e-06"), ("--cd", "5200.0"),
                        ("--beam-axial", "1e-05")):
        assert command[command.index(name) + 1] == value


def test_the_full_preset_releases_the_beams_and_the_report_button_calls_the_report(tmp_path):
    assert float(ui.ALL_NONLINEAR["Beam axial × EA"]) == beam_axial_release.START
    assert ui.report_command(tmp_path)[-2:] == ["components.nonlinear_time_history.run_report", str(tmp_path)]
    assert ui.report_command(tmp_path, "coupling beam 844")[-3:] == ["--member", "coupling beam", "844"]
    with pytest.raises(ValueError, match="beam 742"):
        ui.report_command(tmp_path, "742")


def test_queue_without_a_window_runs_all_jobs_and_records_each_result(tmp_path, monkeypatch):
    from components.nonlinear_time_history import batch_execution
    from components.ui import opensees_studio_case

    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: root)
    monkeypatch.setattr(workflow, "_receipt", lambda root: tmp_path / "links/review.json")
    monkeypatch.setattr(batch_execution, "_memory_sample", lambda pids: (2**40, [2**30] * len(pids)))
    monkeypatch.setattr(batch_execution, "fast_cores", lambda: [])
    codes = iter((0, 1))

    class Ends(Process):
        def poll(self):
            self.returncode = self.code
            return self.code

    def start(*_args, **_options):
        process = Ends()
        process.code = next(codes)
        return process

    jobs = _saved_plans(tmp_path)
    final, folder = ui.run_queue(jobs, 2, queue=ui.Queue(popen=start), pause=0)
    status = json.loads((folder / "Status.json").read_text())
    assert final == status["status"] == "FINISHED" and folder.parent == tmp_path / ui.QUEUE_FOLDER
    assert [(r["direction"], r["status"]) for r in status["jobs"]] == [("XY", "DONE"), ("YX", "FAILED")]
    assert ui.live_queues(tmp_path) == []


def test_stop_file_ends_a_queue_and_a_live_queue_is_listed(tmp_path):
    folder = tmp_path / ui.QUEUE_FOLDER / "now"
    listed = []

    class Waiting(ui.Queue):
        def pump(self):
            listed.append(True)
            (folder / "STOP").touch()

    final, _ = ui.run_queue(_saved_plans(tmp_path), 1, folder=folder, queue=Waiting(), pause=0)
    status = json.loads((folder / "Status.json").read_text())
    assert final == status["status"] == "STOPPED" and listed == [True]
    (folder / "Status.json").write_text(json.dumps(dict(status, status="RUNNING")))
    assert [q["folder"] for q in ui.live_queues(tmp_path)] == [folder]
    assert ui.live_queues(tmp_path, now=status["updated"] + 120) == []


def test_form_hands_the_exact_plans_to_the_windowless_queue(tmp_path, monkeypatch):
    jobs, seen = _saved_plans(tmp_path), {}
    ui.start_queue(jobs, 2, popen=lambda command, **_: seen.update(command=command))
    listed = seen["command"][seen["command"].index("--jobs") + 1]
    monkeypatch.setattr(ui, "still_needed", lambda found: seen.update(jobs=found) or [])
    assert ui.main(["--jobs", listed]) == 0
    assert seen["jobs"] == jobs


def test_fast_cores_are_used_only_when_core_types_differ():
    from components.nonlinear_time_history.batch_execution import fast_cores

    assert fast_cores([(0, 1), (1, 1), (2, 0)]) == [0, 1]
    assert fast_cores([(0, 0), (1, 0)]) == [] == fast_cores([])


@pytest.mark.skipif(sys.platform != "win32", reason="Windows setting")
def test_a_solver_process_asks_windows_for_full_speed():
    from components.nonlinear_time_history import batch_execution as batch

    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        assert batch.power_throttling(child.pid)[0] == 0, "Windows decides before the call"
        assert batch.use_full_speed(child.pid) is True
        assert batch.power_throttling(child.pid) == (1, 0), "speed throttling is controlled and off"
    finally:
        child.communicate(b"\n")
    assert batch.use_full_speed(0) is False


def test_a_run_from_a_terminal_also_uses_the_fast_cores(tmp_path, monkeypatch):
    from components.nonlinear_time_history import batch_execution

    seen = []
    monkeypatch.setattr(batch_execution, "use_fast_cores", seen.append)
    monkeypatch.setattr(d, "run", lambda *a, **k: tmp_path)
    d.main([str(tmp_path), "--event", "Kobe", "--orientation", "XY"])
    assert seen == [os.getpid()]


def _case(root, sha="a" * 64):
    model = root / "model.json"
    model.write_text(json.dumps(dict(nodes={})))
    config = root / "config.json"
    config.write_text(json.dumps(dict(outrigger_layout=dict(variant="M0", damped=False))))
    return SimpleNamespace(root=root, model_path=model, config_path=config, model_sha256=sha, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)


def test_a_run_that_stops_still_gets_its_result_book(tmp_path, monkeypatch):
    from components.nonlinear_time_history import result_book
    from components.ui import opensees_studio_case, opensees_studio_inputs

    record = dict(event="Kobe", component="X", dt=.01, duration=1., source_sha256="d" * 64)
    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: _case(tmp_path))
    monkeypatch.setattr(opensees_studio_inputs, "_linked_motions", lambda case: [record, dict(record, component="Y")])
    monkeypatch.setattr("components.model.common_sections.require_current", lambda root: None)      # a stand-in without a model file
    monkeypatch.setattr(workflow, "_receipt", lambda case: tmp_path / "none.json")

    def stops(*_):
        raise RuntimeError("Nonlinear step failed at t=5.97875s")
    monkeypatch.setattr(d, "run_nonlinear_rc", stops)
    drawn = []
    monkeypatch.setattr(result_book, "build", lambda out: drawn.append((out / "Failed.json").is_file()))
    plan = d.make_plan(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC")
    with pytest.raises(RuntimeError, match="5.97875"):
        d.run(tmp_path, plan)
    assert drawn == [True]

    def no_figure(out):
        raise ValueError("This run has not saved any earthquake step yet.")
    monkeypatch.setattr(result_book, "build", no_figure)
    with pytest.raises(RuntimeError, match="5.97875"):
        d.run(tmp_path, plan)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows file compression")
def test_a_finished_run_is_compressed_after_its_report(tmp_path, monkeypatch):
    from components.nonlinear_time_history import result_book, run_report
    from components.shared import disk_space
    from components.ui import opensees_studio_case, opensees_studio_inputs

    record = dict(event="Kobe", component="X", dt=.01, duration=1., source_sha256="d" * 64)
    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: _case(tmp_path))
    monkeypatch.setattr(opensees_studio_inputs, "_linked_motions", lambda case: [record, dict(record, component="Y")])
    monkeypatch.setattr("components.model.common_sections.require_current", lambda root: None)      # a stand-in without a model file
    monkeypatch.setattr(workflow, "_receipt", lambda case: tmp_path / "none.json")

    def solve(case, plan, devices, records, out):
        (out / "Member_History.csv").write_text("0.005,1234.5\n" * 60_000)
        return dict(status="COMPLETED_FULL_RECORD")
    monkeypatch.setattr(d, "run_nonlinear_rc", solve)
    monkeypatch.setattr(result_book, "build", lambda out: (out / "Table.csv").write_text("1.0,2.0\n" * 60_000))
    monkeypatch.setattr(run_report, "build", lambda out: None)
    out, _ = d.run(tmp_path, d.make_plan(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC"))
    for name in ("Member_History.csv", "Table.csv"):
        assert disk_space.size_on_disk(out / name) < .2 * (out / name).stat().st_size


def test_saved_coupling_demand_is_solved_again_when_its_size_differs_from_the_model(tmp_path, monkeypatch):
    from components.model import lintel_beam_hinge, lintel_demand_opensees as demand

    size = dict(ln_m=2., depth_m=1.5, tw_m=.5, fck_mpa=45.)
    case, solved = _case(tmp_path), []
    case.payload = {}
    monkeypatch.setattr(lintel_beam_hinge, "validate_modal_demand", lambda *a, **k: None)
    monkeypatch.setattr(demand, "lintel_geometry", lambda payload, objects: size)
    monkeypatch.setattr(demand, "run_lintel_demand", lambda *a, **k: solved.append(1) or dict(geometry=size))
    path = d.coupling_demand(case, "ULS")
    assert d.coupling_demand(case, "ULS") == path and len(solved) == 1
    path.write_text(json.dumps(dict(geometry=dict(size, tw_m=.6, fck_mpa=55.8))))
    d.coupling_demand(case, "ULS")
    assert len(solved) == 2 and json.loads(path.read_text())["geometry"] == size


def test_partial_checks_use_the_saved_design_of_the_same_model(tmp_path, monkeypatch):
    from components.nonlinear_time_history import wall_coupling_checks as checks
    from components.ui import opensees_studio_case

    out = tmp_path / "run"
    out.mkdir()
    sha = "a" * 64
    config = dict(model_folder=str(tmp_path), expected_model_sha256=sha, material_basis="PEER", reinforcement_design="set")
    (out / "Nonlinear_RC_Config.json").write_text(json.dumps(config))
    (out / "Inputs.json").write_text(json.dumps(dict(plan=dict(orientation="YX", coupling_beams="HINGE", limit_state="ULS"))))
    (out / "Reinforcement_Design.json").write_text(json.dumps(dict(model_sha256=sha, summary={})))
    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: _case(tmp_path))
    used = {}
    monkeypatch.setattr(checks, "hinge_plan", lambda payload, basis, demand, root, state: used.update(demand=demand) or {"L1": {}})
    monkeypatch.setattr(checks, "review", lambda payload, model, folder, **k: used.update(k, folder=folder) or used)
    d.partial_checks(out, save=False)
    assert used["save"] is False
    assert used["demand"] == out / "Coupling_Beam_Strength.json" and used["plan"] == {"L1": {}}
    assert used["complete"] is False and used["folder"] == out / "NONLINEAR_RC" / "YX" and used["design"]["model_sha256"] == sha
    (out / "Nonlinear_RC_Config.json").write_text(json.dumps(dict(config, expected_model_sha256="e" * 64)))
    with pytest.raises(ValueError, match="model changed"):
        d.partial_checks(out)


def test_a_finished_nonlinear_run_is_shown_as_a_full_record_and_not_repeated(tmp_path, monkeypatch):
    """The queue form reads the gate and the peaks that a fully nonlinear run saves under summary and cases."""
    plan = d.make_plan(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC")
    job = dict(root=tmp_path, name="M6", model_sha256="a", plan=plan)
    folder = d.runs_folder(tmp_path) / "run_1"
    folder.mkdir(parents=True)
    monkeypatch.setattr(ui, "_current_inputs", lambda *a: dict(config_sha256="cfg"))
    (folder / "Inputs.json").write_text(json.dumps(dict(plan=plan, layout="M6", model_sha256="a", config_sha256="cfg")))

    def saved(full, reached):
        case = dict(completion_gate=dict(full_record_completed=full, achieved_time_s=reached, requested_duration_s=reached, full_record_duration_s=40.94),
                    max_floor_edge_drift_X=.0065, max_floor_edge_drift_Y=.0073, peak_base_shear_X_kN=56400., peak_base_shear_Y_kN=42700.)
        (folder / "Completed.json").write_text(json.dumps(dict(status="NONLINEAR_RC_PROCESS_FINISHED", summary=dict(cases=[case]))))
        return d.saved_runs(tmp_path, "a")[0]

    row = dict(zip(ui.COLUMNS, ui.result_row("M6", saved(True, 40.94)), strict=True))
    assert (row["Status"], row["Time s"], row["Drift Y %"], row["Vx kN"]) == ("Full record", "40.94 / 40.94", "0.7300", "56,400")
    assert ui.still_needed([job], alive=lambda _: False) == []
    health = ui.run_health.describe(folder)
    assert (health["state"], health["peak_drift_x_percent"], health["peak_drift_y_percent"]) == ("FULL RECORD", .65, .73)
    row = dict(zip(ui.COLUMNS, ui.result_row("M6", saved(False, 5.)), strict=True))
    assert (row["Status"], row["Time s"]) == ("Trial (partial)", "5.00 / 40.94")
    assert ui.still_needed([job], alive=lambda _: False) == [job]


def test_a_run_that_is_still_setting_up_holds_the_next_start(tmp_path, monkeypatch):
    """The modal solution of the set-up needs 7 GB for a moment. Afterwards the run needs 2 GB."""
    from components.nonlinear_time_history import batch_execution as batch

    plan = d.make_plan(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", reinforcement="DESIGNED")
    queue, log = ui.Queue(), tmp_path / "run.log"
    log.write_text("[EIGEN START]\n")
    queue.workers, gib = 4, 2**30
    queue.active = [dict(plan=plan, log=log, process=SimpleNamespace(pid=1))]
    free = {"available": 14 * gib}
    monkeypatch.setattr(batch, "_memory_sample", lambda pids: (free["available"], [2 * gib] * len(pids)))
    assert not queue._room(dict(plan=plan))
    log.write_text("[EIGEN START]\n[GRAVITY PROGRESS] factor=0.05/1\n")
    assert queue._room(dict(plan=plan))
    free["available"] = 7 * gib
    assert not queue._room(dict(plan=plan))


def test_the_form_checks_all_records_of_the_folder_that_holds_the_layouts(tmp_path):
    (tmp_path / "M3").mkdir()
    assert ui.records_command(tmp_path / "M3")[-2:] == ["components.nonlinear_time_history.record_demands", str(tmp_path.resolve())]
    assert ui.dampers_command(tmp_path / "M3")[-2:] == ["components.sections.fvd_building_sizing", str(tmp_path.resolve())]
    assert ui.common_command(tmp_path / "M3")[-3:] == ["components.nbc105.common_design", str(tmp_path.resolve()), "--report"]
    assert ui.elastic_command(tmp_path / "M3")[-2:] == ["components.linear_time_history.member_check", str(tmp_path / "M3")]
    for command in (ui.records_command, ui.dampers_command, ui.common_command):
        with pytest.raises(ValueError, match="M0 to M6"):
            command(tmp_path)


def test_only_the_first_run_of_a_layout_reserves_the_large_setup_memory(tmp_path, monkeypatch):
    """The coupling-beam solution is saved for each layout, so later runs never reach that peak."""
    from components.nonlinear_time_history import batch_execution

    monkeypatch.setattr(ui.shutil, "disk_usage", lambda root: SimpleNamespace(free=20 * 2**30))
    monkeypatch.setattr(batch_execution, "_memory_sample", lambda pids: (5 * 2**30, [int(2.5 * 2**30)] * len(pids)))
    choice = dict(OPTIONS, level="NONLINEAR_RC", reinforcement="DESIGNED")
    first, second = ui.make_jobs([("M2", tmp_path, "a" * 64)], ["A", "B"], ("XY",), choice)
    log = tmp_path / "first.log"
    log.write_bytes(ui.SETUP_DONE)
    queue = ui.Queue()
    queue.workers, queue.active = 4, [dict(first, process=Process(), log=log)]
    assert not queue._room(second)
    saved = ui.runner.runs_folder(tmp_path) / "Coupling_Beam_Demand"
    saved.mkdir(parents=True)
    (saved / f"SLS_{ui.runner.HINGE_BASIS}_{'a' * 12}_{'b' * 12}.json").write_text("{}")
    assert not queue._room(second)
    (saved / f"ULS_{ui.runner.HINGE_BASIS}_{'a' * 12}_{'b' * 12}.json").write_text("{}")
    assert queue._room(second)


def test_studio_reserve_blocks_only_new_dispatch(tmp_path, monkeypatch):
    job = ui.make_jobs([("M0", tmp_path, "a" * 64)], ["A"], ("XY",), OPTIONS)[0]
    queue = ui.Queue()
    for free, ready in ((12 * 2**30 - 1, False), (12 * 2**30, True)):
        monkeypatch.setattr(ui.shutil, "disk_usage", lambda root: SimpleNamespace(free=free))
        assert queue._room(job) is ready
        assert queue.low_space is (not ready)


def test_intervals_of_every_queue_count_for_the_full_record_with_the_present_model_only(tmp_path):
    row = lambda layout, status, part=1, model="new": dict(layout=layout, pair="Kobe", direction="XY", part=part, status=status, model_sha256=model)
    for name, jobs in (("20261227_100000", [row("M0", "DONE"), row("M1", "FAILED"), row("M2", "DONE", model="old")]),
                       ("20261227_110000", [row("M1", "DONE"), row("M2", "RUNNING"), row("M3", "DONE", part=0)])):
        (tmp_path / name).mkdir()
        (tmp_path / name / "Status.json").write_text(json.dumps(dict(jobs=jobs)))
    found = d._finished_intervals(tmp_path, {f"M{i}": "new" for i in range(4)})
    assert found == {("M0", "Kobe", "XY", "1"), ("M1", "Kobe", "XY", "1")}
