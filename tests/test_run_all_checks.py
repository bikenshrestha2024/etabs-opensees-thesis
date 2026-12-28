"""Queue, commands and window choices of the run-all route. No solver is started here."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from components.model import headless_stage_runs as stages
from components.model import run_all_checks as runner
from components.ui import opensees_studio_run_all as window

SITE = dict(soil="C", Z=.35, I=1., rmu=3.5, omegau=1.4, omegas=1.2, aw_x_m2=1.9, aw_y_m2=2.2)


@pytest.mark.skipif(sys.platform != 'win32', reason='NTFS output compression')
def test_automatic_compression_excludes_histories_and_unfinished_runs(tmp_path):
    run = tmp_path / runner.FOLDER / 'test'
    run.mkdir(parents=True)
    for stage, status in [('NLTHA_TOWER', 'FINISHED'), ('GRAVITY', 'RUNNING')]:
        (run / runner.STATUS).write_text(json.dumps(dict(status=status, jobs=[dict(stage=stage, status='DONE')])))
        runner.compress_finished_linear(tmp_path, run)
        assert not (run / 'Compression.csv').exists()


def _jobs(tmp_path, **options):
    return {job["key"]: job for job in runner.make_jobs(tmp_path / "case", tmp_path, **options)}


def test_publish_seven_layouts_requires_complete_matched_report(tmp_path):
    import csv
    review = tmp_path / "Linear_review" / "stamp"
    review.mkdir(parents=True)
    page = review / "Review.html"
    page.write_text("review")
    for name in ("Recorders.xlsx", "Recorders.docx", "SectionRanges.csv", "PinActions.csv"):
        (review / name).touch()
    rows = [("M" + str(i), state, axis) for i in range(7) for state in ("ULS", "SLS") for axis in ("X", "Y")]
    for entries in [rows[:-1], rows + [rows[0]], rows]:
        with (review / "Sources.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("layout", "state", "axis"))
            writer.writerows(entries)
        if entries == rows:
            window.check_linear_snapshot(page)
        else:
            with pytest.raises(ValueError, match="28"):
                window.check_linear_snapshot(page)
    (review / "PinActions.csv").unlink()
    with pytest.raises(ValueError, match="PinActions"):
        window.check_linear_snapshot(page)


def test_every_stage_and_limit_state_is_listed_with_its_inputs(tmp_path):
    jobs = _jobs(tmp_path, stages=tuple(runner.STAGES), site=SITE, duration=2)
    assert {job["stage"] for job in jobs.values()} == set(runner.STAGES)
    for state in ("ULS", "SLS"):
        assert jobs[f"MRSM_{state}"]["needs"] == [f"DRIFT_{state}"]
        for stage in ("COMBINATIONS", "DRIFT"):
            command = jobs[f"{stage}_{state}"]["command"]
            assert command[command.index("--state") + 1] == state and "--site" in command
    assert jobs["GRAVITY"]["command"][-1] == "GRAVITY_1.0D_1.0L"
    assert jobs["LTHA_Kobe_YX_ULS"]["needs"] == ["DRIFT_ULS", "MODAL_ULS"]
    rc = jobs["NLTHA_RC_Kobe_XY_ULS"]["command"]
    assert jobs["DESIGN"]["needs"] == ["COMBINATIONS_ULS", "COMBINATIONS_SLS"] and jobs["NLTHA_RC_Kobe_XY_ULS"]["needs"] == ["DESIGN"]
    assert jobs["CHECK"]["needs"] == [] and set(jobs["CHECK"]["after"]) == set(jobs) - {"CHECK"}
    assert rc[rc.index("--level") + 1] == "NONLINEAR_RC" and rc[rc.index("--duration") + 1] == "2"


def test_independent_modal_control_only_affects_spectrum_jobs(tmp_path):
    jobs = _jobs(tmp_path, stages=("MRSM", "COMBINATIONS"), independent_axes=True)
    assert sorted(k for k, j in jobs.items() if "--independent-axes" in j["command"]) == [
        "MRSM_SLS", "MRSM_ULS"]
    args = window.command(tmp_path, None, stages=["MRSM"], states=["ULS"], history_state="ULS",
                          events=[], orientation="BOTH", duration=0, workers=1, update_code=False,
                          independent_axes=True)
    assert "--independent-axes" in args


def test_needed_stages_are_added_once(tmp_path):
    jobs = _jobs(tmp_path, stages=("LTHA",), states=("SLS",), events=("Kobe", "Loma Prieta"))
    assert sorted(jobs) == ["DRIFT_ULS", "LTHA_Kobe_XY_ULS", "LTHA_Kobe_YX_ULS", "LTHA_Loma_Prieta_XY_ULS",
                            "LTHA_Loma_Prieta_YX_ULS", "MODAL_ULS"]
    with pytest.raises(ValueError, match="earthquake pair"):
        _jobs(tmp_path, stages=("LTHA",), events=())
    with pytest.raises(ValueError, match="Unknown"):
        _jobs(tmp_path, stages=("GRAVITTY",))


def _job(tmp_path, key, code, stage="DRIFT", needs=()):
    return dict(key=key, stage=stage, title=key, state="ULS", command=[sys.executable, "-c", code], needs=list(needs),
                status="WAITING", results=[], log=str(tmp_path / f"{key}.log"))


@pytest.fixture
def roomy(monkeypatch):
    from components.nonlinear_time_history import batch_execution

    monkeypatch.setattr(batch_execution, "_memory_sample", lambda pids: (10**12, [0] * len(pids)))


def test_check_runs_last_even_after_a_failure(tmp_path, roomy):
    jobs = [dict(_job(tmp_path, "check", "print('[RESULT] checked')"), after=["bad", "slow"]),
            _job(tmp_path, "bad", "raise SystemExit(1)"), _job(tmp_path, "slow", "import time;time.sleep(.3)")]
    assert runner.Runner(tmp_path, jobs, workers=3).work(pause=.02) == "FINISHED WITH ERRORS"
    done = {job["key"]: job for job in jobs}
    assert done["check"]["status"] == "DONE"
    assert done["check"]["started"] >= done["slow"]["started"] + done["slow"]["seconds"] - .2


def test_failure_blocks_only_the_stages_that_need_it(tmp_path, roomy):
    jobs = [_job(tmp_path, "bad", "print('Traceback',flush=True);raise SystemExit('no wall area')"),
            _job(tmp_path, "after_bad", "print(1)", needs=["bad"]),
            _job(tmp_path, "good", "print('[RESULT] drift 1%');print('[OUTPUT] here')")]
    assert runner.Runner(tmp_path, jobs).work(pause=.02) == "FINISHED WITH ERRORS"
    saved = {job["key"]: job for job in json.loads((tmp_path / runner.STATUS).read_text())["jobs"]}
    assert [saved[k]["status"] for k in ("bad", "after_bad", "good")] == ["FAILED", "BLOCKED", "DONE"]
    assert saved["bad"]["results"][-1] == "no wall area"
    assert saved["good"]["results"] == ["[RESULT] drift 1%"] and saved["good"]["output"] == "here"
    assert "BLOCKED" in (tmp_path / "Summary.csv").read_text(encoding="utf-8-sig")


def test_stages_that_write_inside_the_export_never_overlap(tmp_path, roomy):
    sleep = "import time;time.sleep(.6)"
    jobs = [_job(tmp_path, "a", sleep, "MODAL"), _job(tmp_path, "b", sleep, "MRSM"), _job(tmp_path, "c", sleep, "DRIFT")]
    queue = runner.Runner(tmp_path, jobs, workers=3)
    try:
        queue.pump()
        # The first writer creates the element map, so the stage that copies the sources waits as well.
        assert [job["status"] for job in jobs] == ["RUNNING", "WAITING", "WAITING"]
        queue.active["a"].wait(timeout=10)
        queue.pump()
        assert [job["status"] for job in jobs] == ["DONE", "RUNNING", "RUNNING"]
    finally:
        queue.stop()


def test_low_memory_runs_one_stage_at_a_time(tmp_path, monkeypatch):
    from components.nonlinear_time_history import batch_execution

    monkeypatch.setattr(batch_execution, "_memory_sample", lambda pids: (2**30, [0] * len(pids)))
    jobs = [_job(tmp_path, key, "import time;time.sleep(.6)") for key in "ab"]
    queue = runner.Runner(tmp_path, jobs, workers=2)
    try:
        queue.pump()
        assert [job["status"] for job in jobs] == ["RUNNING", "WAITING"]
    finally:
        queue.stop()


def test_stop_file_ends_the_active_solver_and_its_child(tmp_path, roomy):
    import psutil

    child = "import subprocess,sys;p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);print(p.pid,flush=True);p.wait()"
    jobs = [_job(tmp_path, "long", child), _job(tmp_path, "later", "print(1)", needs=["long"])]
    queue = runner.Runner(tmp_path, jobs)
    queue.pump()
    log = tmp_path / "long.log"
    while not log.read_text().strip():
        pass
    pid = int(log.read_text().split()[0])
    (tmp_path / runner.STOP).touch()
    assert queue.work(pause=.02) == "STOPPED"
    assert [job["status"] for job in jobs] == ["STOPPED", "STOPPED"]
    assert not psutil.pid_exists(pid) or not psutil.Process(pid).is_running()


def test_site_values_are_only_prefilled_for_the_study_layouts(tmp_path):
    config = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    config.write_text("{}")
    assert runner.study_site_values(tmp_path) == {}
    config.write_text(json.dumps(dict(outrigger_layout=dict(variant="M2"))))
    assert runner.study_site_values(tmp_path)["Z"] == .35
    saved = tmp_path / runner.FOLDER / runner.SITE
    saved.parent.mkdir(parents=True)
    saved.write_text(json.dumps(dict(SITE, Z=.3)))
    assert runner.study_site_values(tmp_path)["Z"] == .3


def test_window_choices_become_one_command(tmp_path):
    options = dict(stages=["DRIFT", "LTHA"], states=["SLS"], history_state="ULS", events=["Loma Prieta"],
                   orientation="XY", duration="2", workers="1", update_code=True)
    line = window.command(tmp_path, tmp_path / "site.json", **options)
    text = " ".join(line)
    assert "--states SLS" in text and "--event Loma Prieta" in text and line[-1] == "--update-case-code"
    for change, message in ((dict(stages=[]), "stage"), (dict(states=[]), "ULS"), (dict(events=[]), "pair"),
                            (dict(duration="-1"), "seconds")):
        with pytest.raises(ValueError, match=message):
            window.command(tmp_path, None, **{**options, **change})
    assert window.site_values({key: "" for key, _ in window.FIELDS}) is None
    assert window.site_values({key: str(SITE[key]) for key, _ in window.FIELDS})["rmu"] == 3.5
    with pytest.raises(ValueError, match="Missing"):
        window.site_values({"Z": "0.35"})


def test_damping_modes_need_mass_in_both_directions():
    modal = dict(first_mode_reaching_target=dict(X=3, Y=2),
                 rows=[dict(mode=i, period_s=3 / i) for i in range(1, 5)])
    assert stages.damping_modes(modal) == dict(damping_period_1_s=3., damping_period_2_s=1., modes_to_check=3,
                                               Tn_x_s=1., Tn_y_s=1.5)
    modal["first_mode_reaching_target"]["X"] = None
    with pytest.raises(ValueError, match="90%"):
        stages.damping_modes(modal)


def test_layouts_beside_the_export_follow_it(tmp_path):
    for name in ("M0", "M1", "M2", "Other"):
        (tmp_path / name).mkdir()
        if name != "M0":
            (tmp_path / name / "OpenSees_Complete_Model_Data_V118.json").touch()
    folders = runner.layout_folders(tmp_path / "M2")
    assert [p.name for p in folders] == ["M2", "M1"]
    line = window.command(folders[0], None, stages=["GRAVITY"], states=["ULS"], history_state="ULS", events=[],
                          orientation="XY", duration="0", workers="1", update_code=False, others=folders[1:])
    assert line[4:6] == [str(p) for p in folders] and line[6] == "--stages"


def test_one_summary_covers_every_layout(tmp_path):
    runs = {}
    for name in ("M0", "M1"):
        runs[name] = tmp_path / name
        runs[name].mkdir()
        job = dict(title="Gravity", state="", status="DONE", results=["Load 1 kN"], seconds=2)
        (runs[name] / runner.STATUS).write_text(json.dumps(dict(jobs=[job])))
    text = runner.write_layout_summary(tmp_path / "All.csv", runs).read_text(encoding="utf-8-sig").splitlines()
    assert text[1:] == [f"{n},Gravity,,DONE,2,Load 1 kN," for n in runs]


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_both_studios_start_the_same_window(monkeypatch, tmp_path, edition):
    pytest.importorskip("PySide6")
    from components.ui import opensees_studio_module as module
    from components.ui import opensees_studio_native as native

    case = SimpleNamespace(root=tmp_path, model_sha256="m", config_sha256="c", source_edb_sha256="e",
                           can_launch_analyses=True, edition=edition)
    monkeypatch.setattr(native, "load_case", lambda folder: case)
    started = []
    monkeypatch.setattr(native.subprocess, "Popen", lambda args, **options: started.append(args))
    native._open_gui_stage(None, case, SimpleNamespace(current=lambda: True), window.ACTION, edition=edition)
    assert started[0][-2:] == ["--stage", window.ACTION]
    opened = []
    monkeypatch.setattr(module.run_all_ui, "open_run_all", lambda parent, item: opened.append(item))
    module._launch_analysis(None, case, window.ACTION)
    assert opened == [case]


def test_pinned_layouts_block_replaced_loads_and_mixed_templates(tmp_path, monkeypatch):
    from components.model.outrigger_layout import CONFIG, LOADS, MODEL, PRESETS
    from components.ui import opensees_studio_case as cases
    pref = tmp_path / "prefs" / "study.json"
    monkeypatch.setattr(window, "_study_preference", lambda: pref)
    monkeypatch.setattr(cases, "load_case", lambda p: SimpleNamespace(root=p, can_launch_analyses=True))
    for name in PRESETS:
        d = tmp_path / name
        d.mkdir()
        (d / LOADS).write_text(name)
        (d / MODEL).write_text("model")
        (d / CONFIG).write_text(json.dumps(dict(outrigger_layout=dict(
            variant=name, source_sha256={CONFIG: "settings", LOADS: "loads"}))))
    root, source = window.remember_study(tmp_path)
    assert json.loads(pref.read_bytes())["source"] == source
    for name in PRESETS:
        assert window.saved_layout(root, name, source).root.name == name
    (root / "M4" / LOADS).write_text("changed")
    with pytest.raises(ValueError, match="study changed"):
        window.saved_layout(root, "M6", source)
    bad = root / "M3" / CONFIG
    bad.write_text(bad.read_text().replace("settings", "new"))
    with pytest.raises(ValueError, match="M3"):
        window.study_source(root)


def test_main_gui_and_sequence_window_offer_run_all():
    root = Path(runner.__file__).resolve().parents[2]
    for name in ("application.py", "opensees_studio_sequence.py"):
        assert f'"{window.ACTION}"' in (root / "components" / "ui" / name).read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows file compression")
def test_new_results_are_compressed_when_the_layout_is_finished(tmp_path, roomy, monkeypatch):
    import os

    from components.shared import disk_space

    export, run = tmp_path / "M6", tmp_path / "M6" / "09" / "run"
    (export / "07_NONLINEAR_TIME_HISTORY").mkdir(parents=True)
    run.mkdir(parents=True)
    old, new, history = export / "old.csv", export / "05.csv", export / "07_NONLINEAR_TIME_HISTORY" / "active.csv"
    for path in (old, history):
        path.write_text("1.0,2.0\n" * 60_000)
    os.utime(old, (1000., 1000.))
    code = f"open({str(new)!r}, 'w').write('1.0,2.0\\n' * 60_000)"
    monkeypatch.setattr(runner, "prepare", lambda folder, **k: (run, [_job(run, "MRSM", code)], {}))
    monkeypatch.setattr(runner, "study_site_values", lambda folder: None)
    assert runner.main([str(export)]) == 0
    size = {p.name: disk_space.size_on_disk(p) / p.stat().st_size for p in (old, new, history)}
    assert size["05.csv"] < .2 and size["old.csv"] >= 1 and size["active.csv"] >= 1


def test_direct_study_dry_run_uses_pinned_inputs_and_all_linear_jobs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("components.model.common_sections.require_current_study", lambda root: None)      # a stand-in without model files
    pin = tmp_path / "study.json"
    pin.write_text(json.dumps(dict(root=str(tmp_path), source={"loads": {}})))
    monkeypatch.setattr(window, "_study_preference", lambda: pin)
    monkeypatch.setattr(window, "study_source", lambda root: {"loads": {}})
    monkeypatch.setattr(runner, "study_site_values", lambda folder: SITE)
    seen = []

    def plan(folder, *, preview, stages, states, **options):
        assert preview and tuple(stages) == runner.LINEAR_STAGES and tuple(states) == runner.STATES
        seen.append(folder.name)
        return folder, _jobs(tmp_path, stages=stages, states=states).values(), dict(model_sha256="abc", config_sha256="def")

    monkeypatch.setattr(runner, "prepare", plan)
    assert runner.main(["--linear-layouts", "--dry-run"]) == 0
    assert seen == [f"M{i}" for i in range(7)]
    log = capsys.readouterr().out
    assert "MRSM_SLS" in log and "COMBINATIONS_ULS" in log and "NLTHA" not in log
    assert list(tmp_path.iterdir()) == [pin]
    monkeypatch.setattr(window, "study_source", lambda root: {"loads": {"M1": "changed"}})
    with pytest.raises(SystemExit):
        runner.main(["--linear-layouts", "--dry-run"])
    assert len(seen) == 7


def test_direct_layouts_reject_unsafe_choices_before_start(tmp_path, monkeypatch):
    monkeypatch.setattr(window, "study_source", lambda root: {})
    monkeypatch.setattr(runner, "study_site_values", lambda p: dict(SITE, Z=.4 if p.name == "M6" else .35))
    monkeypatch.setattr(runner, "prepare", lambda *a, **kw: pytest.fail("unexpected start"))
    for args in ([], ["--stages", "NLTHA_RC"], ["--only", "M1", "M1"], ["--states", "SLS"],
                 ["--stages", "DESIGN"], ["--only", "M9"]):
        with pytest.raises(SystemExit):
            runner.main([str(tmp_path), "--linear-layouts", *args])
    with pytest.raises(SystemExit):
        runner.main([])


def test_full_window_preset_and_direct_runner_share_one_plan(tmp_path, monkeypatch):
    monkeypatch.setattr("components.model.common_sections.require_current_study", lambda root: None)      # a stand-in without model files
    folders = [tmp_path / f"M{i}" for i in (6, 0, 1, 2, 3, 4, 5)]
    cmd = window.command(folders[0], None, stages=runner.LINEAR_STAGES, states=runner.STATES,
                         history_state="ULS", events=[], orientation="XY", duration=0,
                         workers=1, update_code=False, others=folders[1:])
    assert cmd[4:7] == [str(tmp_path), "--linear-layouts", "--only"]
    monkeypatch.setattr(window, "study_source", lambda p: {"loads": {}})
    monkeypatch.setattr(runner, "study_site_values", lambda p: SITE)
    planned = []

    def plan(folder, *, preview=False, **opts):
        assert preview
        planned.append(folder)
        if folder.name == "M5":
            raise ValueError("late case is stale")
        return folder, [], dict(model_sha256="abc")

    monkeypatch.setattr(runner, "prepare", plan)
    with pytest.raises(SystemExit):
        runner.main(cmd[4:])
    assert planned == folders


def test_direct_single_case_blocks_changed_load_after_plan(tmp_path, monkeypatch):
    monkeypatch.setattr("components.model.common_sections.require_current_study", lambda root: None)      # a stand-in without model files
    sources = iter([{"loads": "before"}, {"loads": "after"}])
    monkeypatch.setattr(window, "study_source", lambda p: next(sources))
    monkeypatch.setattr(runner, "study_site_values", lambda p: SITE)
    monkeypatch.setattr(runner, "prepare", lambda folder, **kw: (folder, [], dict(model_sha256="abc")))
    with pytest.raises(ValueError, match="changed after planning"):
        runner.main([str(tmp_path), "--linear-layouts", "--only", "M6"])


def test_layout_heading_distinguishes_displayed_results_from_batch(tmp_path):
    case = SimpleNamespace(root=tmp_path / "M0")
    statuses = {"M1": {"status": "RUNNING"}, "M0": {"status": "FINISHED"}}
    assert window._layout_results(case, statuses, False) == "M0 · Saved results"
    assert "M1 Running" in window._layout_results(case, statuses, True)
    assert "No saved run" in window._layout_results(case, {}, False)


def test_saved_case_opens_individual_results_and_distinct_batch(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk
    from components.model.outrigger_layout import MODEL
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Window display unavailable: {exc}")
    root.withdraw()
    for i in range(7):
        folder = tmp_path / f"M{i}"
        folder.mkdir()
        (folder / MODEL).touch()
    config = tmp_path / "config.json"
    config.write_text('{"core_trial":{"v_steel":true}}')
    case = SimpleNamespace(root=tmp_path / "M0", config_path=config, model_sha256="abc",
                           config_sha256="cfg", payload=dict(nodes=[], frames=[], shells=[]))
    monkeypatch.setattr(runner, "study_site_values", lambda folder: SITE)
    monkeypatch.setattr(window, "read_status", lambda folder: (None, None))
    # Import Studio annotations before replacing subprocess.Popen in this test.
    from components.ui import opensees_studio_module  # noqa: F401
    monkeypatch.setattr(window.subprocess, "Popen", lambda *a, **kw: pytest.fail("unexpected process"))

    def buttons(widget):
        for child in widget.winfo_children():
            if isinstance(child, ttk.Button):
                yield child.cget("text")
            yield from buttons(child)

    try:
        only = window.open_run_all(root, case, single=True)
        assert "Start M0 only" in list(buttons(only))
        assert only == window.open_run_all(root, case, single=True)
        assert "Studio · Py" in list(buttons(only)) and "Studio · Tcl" in list(buttons(only))
        tabs = next(w for w in only.winfo_children() if isinstance(w, ttk.Notebook))
        assert [tabs.tab(tab, "text") for tab in tabs.tabs()] == [
            "Results", "Run setup", "Model & sizes", "More tools"]
        assert tabs.index("current") == 1  # No saved analysis yet.

        def descendants(widget):
            for item in widget.winfo_children():
                yield item
                yield from descendants(item)

        only.geometry("800x520")
        for tab in tabs.tabs():
            tabs.select(tab)
            root.update()
            for item in descendants(only):
                if isinstance(item, ttk.Button) and item.cget("text") in {
                        "Studio · Py", "Studio · Tcl", "Start M0 only", "Stop"}:
                    assert item.winfo_viewable() and item.winfo_width() >= item.winfo_reqwidth()
        canvas = next(w for w in descendants(only.nametowidget(tabs.select())) if isinstance(w, tk.Canvas))
        body = canvas.winfo_children()[0]
        assert body.winfo_height() >= body.winfo_reqheight()
        assert int(canvas.cget("scrollregion").split()[-1]) >= body.winfo_reqheight()

        messages = ["[RESULT] " + "Long result " * 30, "Y direction result"]
        job = dict(key="MRSM_ULS", stage="MRSM", state="ULS", title="Response spectrum",
                   seconds=7, status="DONE", results=messages)
        status = dict(model_sha256="abc", config_sha256="cfg", jobs=[job], status="FINISHED")
        monkeypatch.setattr(window, "read_status", lambda folder: (folder / "saved", status))
        batch = window.open_run_all(root, case, linear=True)
        root.update()
        saved = next(w for w in batch.winfo_children() if isinstance(w, ttk.Notebook))
        assert saved.index("current") == 0
        table = next(w for w in descendants(batch) if isinstance(w, ttk.Treeview))
        table.selection_set("MRSM_ULS")
        root.update()
        assert table.set("MRSM_ULS", "result").endswith("…  (+1)")
        full = next(w for w in descendants(batch) if isinstance(w, tk.Text))
        assert "\n".join(messages) in full.get("1.0", "end")
        assert full.cget("state") == "disabled"
        assert batch != only and "Start M0–M6" in list(buttons(batch))
    finally:
        root.destroy()


def test_initial_is_check_precedes_seismic_work_even_with_multiple_workers(tmp_path, roomy):
    jobs = _jobs(tmp_path, stages=runner.LINEAR_STAGES)
    assert jobs["IS_INITIAL"]["needs"] == ["GRAVITY"]
    for state in runner.STATES:
        for stage in ("COMBINATIONS", "RAYLEIGH", "DRIFT", "MODAL"):
            assert jobs[f"{stage}_{state}"]["needs"] == ["IS_INITIAL"]
        assert jobs[f"MRSM_{state}"]["needs"] == [f"DRIFT_{state}"]
    # Fail the initial stage. No dependent solver should launch, even with spare slots.
    for key, job in jobs.items():
        job["command"] = [sys.executable, "-c", "raise SystemExit(1)" if key == "IS_INITIAL" else "pass"]
    assert runner.Runner(tmp_path, list(jobs.values()), workers=4).work(pause=.02) == "FINISHED WITH ERRORS"
    assert jobs["CHECK"]["status"] == jobs["GRAVITY"]["status"] == "DONE"
    assert jobs["IS_INITIAL"]["status"] == "FAILED"
    assert all(job["status"] == "BLOCKED" and "started" not in job
               for key, job in jobs.items() if key not in {"CHECK", "GRAVITY", "LOAD_PATH", "IS_INITIAL"})


def test_separate_initial_and_sls_requests_do_not_invent_dependencies(tmp_path):
    single = _jobs(tmp_path, stages=["IS_INITIAL"], states=["ULS"])
    assert single["IS_INITIAL"]["needs"] == []
    sls = _jobs(tmp_path, stages=["MRSM"], states=["SLS"])
    assert sls["DRIFT_SLS"]["needs"] == [] and "IS_INITIAL" not in sls


def test_the_member_check_under_the_records_follows_the_design(tmp_path):
    jobs = {j["key"]: j for j in runner.make_jobs(tmp_path, tmp_path, stages=["COMBINATIONS", "DESIGN", "LTHA_MEMBERS", "CHECK"], states=["ULS"])}
    assert jobs["LTHA_MEMBERS"]["needs"] == ["DESIGN"] and jobs["LTHA_MEMBERS"]["command"][3] == "components.linear_time_history.member_check"
    assert "LTHA_MEMBERS" in jobs["CHECK"]["after"] and "LTHA_MEMBERS" in runner.DEFAULT_STAGES and runner.MEMORY["LTHA_MEMBERS"]
