"""Trial runs in the run form and their reports. [REF docs/source/tests/test_trial_runs.py.md]"""
import json
import os
import time

import pytest

from components.nonlinear_time_history import bar_pack, report_tables
from components.ui import studio_damped_nltha as form, trial_runs

PLAN = dict(event="Gorkha", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", peak_window=True, duration_s=7.5, start_s=41.785, peak_part=1, coupling_beams="HINGE")


def _run(outputs, place, run="A", folder="M5_Gorkha_XY_ULS_1", identity=True, control=None, **files):
    path = outputs / place / run / folder
    path.mkdir(parents=True)
    (path / "Inputs.json").write_text(json.dumps(dict(layout="M5", model_sha256="m", plan=PLAN)))
    if identity:
        (path.parent / "Identity.json").write_text("{}")
    if control:
        (path / "Control").mkdir()
        (path / "Control/Progress.json").write_text(json.dumps(dict(schema="pilot-control-v1", run_id="r", pid=os.getpid(), **control)))
    for name, value in files.items():
        (path / f"{name}.json").write_text(json.dumps(value))
    return path


def test_assigned_sizes_refreshes_l5_hold_independently_of_trial1(tmp_path):
    tk = pytest.importorskip("tkinter")
    from components.ui.trial_comparison import Comparison
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    try:
        view = Comparison(root, tmp_path, None)
        trial1 = tmp_path / trial_runs.QUEUE / "PAUSE_STARTS"
        l5 = tmp_path / "Study42/Trials/PAUSE_STARTS"
        for marker in (trial1, l5):
            marker.parent.mkdir(parents=True)
        trial1.touch()
        view.update([])
        initial = view.summary.cget("text")
        assert initial.startswith("Assigned sizes") and "New starts held" not in initial
        l5.touch()
        view.update([])
        assert view.summary.cget("text") == initial                           # no run of that study works, so its hold says nothing here
        view.labels = {tmp_path: ("M0 · L5R40", "Kobe XY · Part 1", "1 s")}
        view._heads()
        assert "L5R40 · New starts held" in view.summary.cget("text")
        l5.unlink()
        view.update([])
        assert view.summary.cget("text") == initial and trial1.exists()
    finally:
        root.destroy()


def test_a_short_table_starts_right_below_its_header(tmp_path):
    """A table that is lower than the window could be pulled down, which left an empty band above the first row."""
    tk = pytest.importorskip("tkinter")
    from components.ui.trial_comparison import Comparison
    from components.ui.trial_sizes import _Item
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    try:
        root.geometry("900x600")
        view = Comparison(root, tmp_path, None)
        view.box.pack(fill="both", expand=True)
        root.update()
        view.labels, view.data = {tmp_path: ("M0 · Final sizes", "Kobe XY", "1 s")}, {tmp_path: [_Item(1, "Coupling beam", "a", "600 × 1500", "", "14Ø32   ·   2000 mm clear")]}
        view._rebuild()
        end = time.time() + .4
        while time.time() < end:                                              # the table is drawn again 70 ms after a change of its height
            root.update()
        view._y("scroll", -9, "units")
        assert view.table.canvasy(0) == 0 and view.fixed.canvasy(0) == 0
        words = [view.fixed.itemcget(k, "text") for k in view.fixed.find_all() if view.fixed.type(k) == "text"]
        assert words[0].startswith("Beam") and words[1].startswith("Coupling beam size")
        assert any("600 × 1500, clear span 2,000 mm  (1)" == view.table.itemcget(k, "text") for k in view.table.find_all() if view.table.type(k) == "text")
    finally:
        root.destroy()


def test_all_running_groups_only_identical_floor_schedules():
    from components.ui.trial_comparison import _rows
    from components.ui.trial_sizes import _Item
    a = [_Item(s, "Beam", str(s), "650 × 1050", z, "6Ø32")
         for s in (1, 2, 13) for z in ("START", "END")]
    b = [x._replace(size="950 × 1150") if x.floor == 13 else x for x in a]
    b.append(_Item(13, "FVD", "71", "Cd 5200   α 0.4"))
    rows = list(_rows([a, b, None]))
    beams = [r for r in rows if r.family == "Beam"]
    assert [(r.where, r.different) for r in beams] == [("1–2", False), ("13", True)]
    assert beams[1].values == ("650 × 1050  (1)", "950 × 1150  (1)", None)
    fvd = next(r for r in rows if r.family == "FVD")
    assert fvd.different and fvd.values == ("None", "Cd 5200   α 0.4  (1)", None)
    assert not next(r for r in rows if r.family == "Brace").different


def test_compare_tracks_bars_even_when_counts_and_sections_match():
    from components.ui.trial_comparison import _bar_changes, _rows
    from components.ui.trial_sizes import _Item
    a = _Item(1, "Shear wall", "Y1", "600 × 4000", "", "Web Ø20 @ 125")
    b = a._replace(detail="Web Ø20 @ 100")
    assert not next(r for r in _rows([[a], [b]]) if r.family == "Shear wall").different
    row, = _bar_changes([[a], [b], None])
    assert row.values == (a.detail, b.detail, None) and "Y1" in row.where


def test_comparison_uses_only_live_runs_and_keeps_duplicate_motion_names_separate(tmp_path, monkeypatch):
    from components.ui.trial_comparison import live_column
    from components.nonlinear_time_history import pilot_control
    monkeypatch.setattr(pilot_control, "read_status", lambda control: {"live": True})
    saved = {"folder": tmp_path / "first", "card": {"plan": PLAN}}
    other = dict(saved, folder=tmp_path / "second")
    columns = [live_column(name, s, "RUNNING", "2 / 7.5", "Background") for name, s in
               (("M5 present", saved), ("M5 Trial 1", other))]
    assert len(dict(columns)) == 2 and columns[0][1][0] != columns[1][1][0]
    for status in ("Interval done", "PAUSED LIVE", "Ended early", "WAITING"):
        assert live_column("M5 present", saved, status, "", "Background") is None
    monkeypatch.setattr(pilot_control, "read_status", lambda control: {"live": False})
    assert live_column("M5 present", saved, "RUNNING", "", "Background") is None


def test_trial_sizes_count_members_once_and_keep_floor_ranges():
    from components.ui.trial_sizes import _summary, _Item
    rows = [_Item(floor, "Beam", str(floor), "950 × 1150", zone, "6Ø32")
            for floor in (1, 2, 5) for zone in ("START", "END")]
    assert list(_summary(rows)) == [("Beam", "950 × 1150", "1–2, 5", 3)]


def test_trial_sizes_reject_changed_saved_file(tmp_path):
    from components.ui.trial_sizes import _read
    from hashlib import sha256
    path = tmp_path / "Inputs.json"
    path.write_bytes(b'{"layout":"M5"}')
    digest = sha256(path.read_bytes()).hexdigest()
    assert _read(path, digest)["layout"] == "M5"
    path.write_bytes(b'{"layout":"M6"}')
    with pytest.raises(ValueError, match="Inputs.json"):
        _read(path, digest)


def test_changes_match_member_and_zone_even_if_section_size_is_unchanged():
    from components.ui.trial_sizes import _view, _Item
    a = _Item(13, "Beam", "287", "950 × 1150", "START", "10Ø32")
    b = a._replace(detail="12Ø32")
    common = a._replace(zone="END")
    matches = list(_view([a, common], [common, b], True))
    assert [row for row, different in matches if different] == [
        (13, "Beam", "287", "START", "950 × 1150", "10Ø32", "950 × 1150", "12Ø32")]
    assert list(_view([a], None, False, "Beam")) == [(("Beam", "950 × 1150", "13", 1, "—", 0), False)]


def test_sizing_counts_replacement_dampers_only_once():
    from components.ui.trial_sizes import _leg_rows
    devices = [dict(tag=710020, source_frame="858", storey=13, axis="X", bay="FG",
                    parameters=dict(Cd=5200, alpha=.4, K=300000))]
    config = dict(supplemental_fvd=dict(devices=devices, host_policy="REPLACE"))
    card = dict(devices=devices, plan=dict(host_policy="REPLACE", braces="BUCKLING"))
    frames = {("BRACE", "858"): (13, ()), ("BRACE", "900"): (25, (406.4, 20))}
    rows = list(_leg_rows(card, config, frames, int))
    assert [(r.floor, r.family, r.member) for r in rows] == [(25, "Brace", "900"), (13, "FVD", "710020")]
    assert rows[0].size == "CHS 406.4 × 20" and "5200" in rows[1].size and "0.4" in rows[1].size
    devices.append(devices[0])
    with pytest.raises(ValueError, match="hosts"):
        list(_leg_rows(card, config, frames, int))


def test_same_name_does_not_share_a_sizing_selection(tmp_path):
    from components.ui.trial_sizes import _signature, _prepared
    paths = []
    for place in ("OutriggerBeams/T1/Nonlinear_M0_M6/Prepared", "Study42/Trials/OtherInspected"):
        path = _run(tmp_path, place)
        for name in ("Nonlinear_RC_Config", "Reinforcement_Design", "Coupling_Beam_Strength"):
            (path / (name + ".json")).write_text("{}")
        paths.append(path)
    assert set(_prepared(tmp_path).values()) == set(paths)
    assert _signature(paths[0]) != _signature(paths[1])
    (paths[0] / "Reinforcement_Design.json").unlink()
    with pytest.raises(FileNotFoundError):
        _signature(paths[0])


def test_trials_are_found_outside_the_case_folders(tmp_path):
    outputs = tmp_path / "outputs"
    first = _run(outputs, "OutriggerBeams/T1/Nonlinear/Runs")
    os.utime(first / "Inputs.json", (1, 1))
    second = _run(outputs, "Study42/Trials/Runs", Failed=dict(status="STOPPED"))
    _run(outputs, "Study42/Trials/Runs", run="B", identity=False)                       # no identity, so it is no trial
    assert [(name, saved["folder"], saved["result"].get("status")) for name, saved in trial_runs.runs(outputs)] == [
        ("M5 present", second, "STOPPED"), ("M5 Trial 1", first, None)]
    assert trial_runs.outputs_of(outputs / "Depth650_4000/Cases/M0") == outputs.resolve()
    assert trial_runs.outputs_of(tmp_path) is None and trial_runs.runs(None) == []


def test_b21_progress_before_inputs_and_separate_trial_discovery(tmp_path):
    from components.ui import trial_gorkha as g
    assert trial_runs.monitor_study("OutriggerBeamsB21")
    assert not g.progress(tmp_path)
    file = tmp_path / "OutriggerBeams/B21/Progress.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps(dict(status="WAITING", message="Waiting for memory", pid=500)))
    assert g.progress(tmp_path) == "B21 · WAITING · Waiting for memory"
    path = _run(tmp_path, "OutriggerBeams/B21/Nonlinear/Runs", "OutriggerBeamsB21_" + g._RUN)
    (name, saved), = trial_runs.runs(tmp_path)
    assert name == "M5 B21" and saved["folder"] == path == g._folder(tmp_path, "B21")
    rows, warning = g._Reader(tmp_path).read({}, "Common time", "All")
    assert "B21" in warning and rows[1][1:] == ("Unavailable", "Pending", "Pending", "Pending")
    assert file.is_file()


def test_b21_preview_before_modal_or_prepared_fails_closed_on_unpinned_model(tmp_path, monkeypatch):
    from components.ui import trial_gorkha as g
    from components.ui.trial_sizes import _Item
    marker = tmp_path / "OutriggerBeams/B21/Built.json"
    marker.parent.mkdir(parents=True)
    marker.write_text("{}")
    reader = g._Reader(tmp_path)
    rows, warning = reader.read({}, "Assigned sizes", "All")
    assert "B21" in warning and rows[1][1] == "Unavailable"
    monkeypatch.setattr(g, "_built", lambda *a: [_Item(25, "Brace", "1308", "CHS 406.4 × 21")])
    rows, warning = reader.read({}, "Common time", "All")
    assert not warning and rows[0][1] == "Built · Awaiting setup" and rows[1][1] == "Pending"
    assert rows[3][1] == "Not installed" and rows[5][1] == "CHS 406.4 × 21 (1)"
    assert all(r[1] == "Pending" for r in rows[6:])


@pytest.mark.parametrize("ext", ["xlsx", "docx"])
def test_gorkha_pair_opens_only_verified_original_and_l5_reports(tmp_path, monkeypatch, ext):
    from hashlib import sha256
    from tkinter import messagebox
    from components.ui import trial_gorkha as g, trial_review

    reports = tmp_path / "REPORTS"
    root = reports / "STUDIES/BEAM650X1050"
    folder = root / "REVIEW_50"
    folder.mkdir(parents=True)
    evidence = folder / "GorkhaXY.json"
    office = folder / f"Depth650_Review_50.{ext}"
    sources, opened, errors = {}, [], []
    monkeypatch.setattr(trial_review, "_report_root", lambda: root)
    monkeypatch.setattr(trial_review, "_sources", lambda _: sources)
    monkeypatch.setattr(os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(messagebox, "showerror", lambda title, msg, parent: errors.append(msg))
    pair = dict(status="DIAGNOSTIC_COMPARED", pending=[], jobs=[], inputs={}, runs={})
    for study, variant in (("L5R40", "L5R40"), ("OutriggerBeamsT1", "Original")):
        job = study + "_" + g._RUN
        pins = {key + "_sha256": sha256((job + key).encode()).hexdigest()
                for key in ("identity", "inputs", "model", "member", "finished", "completed")}
        sources[job] = dict(job=job, variant=variant, closed=[], run=g._RUN, states="3100", samples="376", **pins)
        pair["jobs"].append(job)
        pair["inputs"][study] = dict(job=job, event="Gorkha", start_s=41.785, duration_s=7.5, **pins)
        pair["runs"][study] = dict(job=job, states=3100, samples=376, relaxed_steps=0, **pins)
    g._open_pair_report(None, ext)
    assert len(errors) == 1 and not opened
    office.write_bytes(b"paired report")
    evidence.write_text(json.dumps(pair))
    (reports / "INDEX.csv").write_text("file,sha256\n" + "".join(
        f"{p.relative_to(reports).as_posix()},{sha256(p.read_bytes()).hexdigest()}\n" for p in (office, evidence)))
    g._open_pair_report(None, ext)
    assert opened == [str(office)] and len(errors) == 1
    original = sources["OutriggerBeamsT1_" + g._RUN]
    original["variant"] = "Common"
    g._open_pair_report(None, ext)
    original["variant"] = "Original"
    with monkeypatch.context() as patch:
        patch.setitem(original, "member_sha256", "changed")
        g._open_pair_report(None, ext)
    office.write_bytes(b"edited")
    g._open_pair_report(None, ext)
    office.write_bytes(b"paired report")
    evidence.write_bytes(b"{}")
    g._open_pair_report(None, ext)
    assert opened == [str(office)] and len(errors) == 5


def test_gorkha_common_time_ignores_partial_rows_and_preserves_completed_trials(tmp_path, monkeypatch):
    from components.ui import trial_gorkha as g
    from components.ui.trial_sizes import _Item
    import numpy as np
    monkeypatch.setattr(g, "_COUNTS", {"BRACE": 1})
    monkeypatch.setattr(g, "_METRICS", (("Brace", "Axial · kN", "BRACE", ("N",)),))
    monkeypatch.setattr(g, "_read_column", lambda *a: [_Item(25, "Beam", "1", "950 × 1150", "END", "Links @ 75"),
                                                      _Item(13, "Brace", "1308", "CHS 406.4 × 21")])
    reader, states = g._Reader(tmp_path), {}
    for trial, samples in (("B21", [0, 10, .02, -15, .04]), ("L5R40", [0, 20, .02, -25, .04, 30])):
        root, study = g._CASES[trial]
        path = _run(tmp_path, root + "/Runs", study + "_" + g._RUN, Nonlinear_RC_Config={},
                    Reinforcement_Design={}, Coupling_Beam_Strength={})
        states[path] = "RUNNING" if trial == "B21" else "Interval done"
        job = dict(study=study, plan=PLAN, layout="M5", motion_x_sha256="a", motion_y_sha256="b")
        (path.parent / "Identity.json").write_text(json.dumps(dict(job=job)))
        data = path / "NONLINEAR_RC/XY"
        data.mkdir(parents=True)
        index = dict(groups=[dict(category="BRACE", members=["1308"], channels=["N"], first=0)],
                     number="float32, little endian, one row per sample", columns=2,
                     data="Member_History.f32", step_s=.02, first_column="time_s")
        (data / "Member_History_Index.json").write_text(json.dumps(index))
        np.array(samples, dtype="<f4").tofile(data / index["data"])
    rows, warning = reader.read(states, "Common time", "All")
    assert not warning and rows[0][-1] == "Interval done"
    assert rows[1][1] == rows[1][-1] == "Partial · 0.020 / 7.500 s" and rows[2][1].startswith("1 zone")
    assert rows[3][1] == "Not installed" and rows[5][1] == "CHS 406.4 × 21 (1)"
    assert rows[6][1].startswith("15 ·") and rows[6][-1].startswith("25 ·")
    rows, warning = reader.read(states, "Latest per trial", "Brace")
    assert not warning and "1308" in rows[6][0] and rows[6][-1].startswith("30 ·")
    rows, _ = reader.read(states, "Completed checks", "All")
    assert rows[1][-1] == "Pending"  # Progress alone is insufficient without a finished receipt.
    job["motion_x_sha256"] = "different"
    (path.parent / "Identity.json").write_text(json.dumps(dict(job=job)))
    rows, warning = reader.read(states, "Common time", "All")
    assert "blocked" in warning and rows[1][-1] == "Mismatch" and rows[6][-1] == "Check inputs"


def test_gorkha_ratio_detail_keeps_member_floor_and_reference_type():
    from components.ui import trial_gorkha as g
    records = {"beam_shear": dict(family="Beam", title="Shear", reference=False,
                                  samples=[[25, "a", 1.1], [13, "a", .9], [13, "b", .5]]),
               "brace_tension": dict(family="Brace", title="Tension", reference=True, samples=[[13, "c", 1.3]])}
    detail = g._ratios(records)
    assert detail["Beam"]["S25 · a", "Screen · Shear"] == "OVER 1.10000"
    assert detail["Beam"]["S13 · a", "Screen · Shear"] == "Within 0.90000"
    assert len(detail["Beam"]) == 3 and not detail["Column"]
    assert list(detail["Brace"].values()) == ["Review 1.30000"]
    assert detail["All"]["Beam", "Screen · Shear"] == "OVER 1.10000 · S25 · a"
    for bad in ([13, "a", .3], [25, "e", float("nan")]):
        with pytest.raises(ValueError):
            g._ratios({"bad": dict(records["beam_shear"], samples=[[13, "a", .2], bad])})


def test_a_trial_lives_while_its_worker_holds_the_lock(tmp_path, monkeypatch):
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", control=dict(status="RUNNING", stage="STEP", time_s=.5, target_s=7.5))
    assert trial_runs.alive(folder) is False                                           # the file says RUNNING, but no worker holds the lock
    from components.nonlinear_time_history import pilot_control
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    assert trial_runs.alive(folder) is True
    assert trial_runs.alive(_run(tmp_path, "OutriggerBeams/T2/Nonlinear/Runs")) is None   # still in setup
    named = tmp_path / "M5" / f"1_{os.getpid()}"
    monkeypatch.setattr(trial_runs.run_health, "process_alive", lambda path: path.name)
    assert trial_runs.alive(named) == named.name                                       # other runs keep their own check


def test_separate_trial_roots_and_preparations(tmp_path):
    for arm in ("T1", "T2"):
        for place in ("Nonlinear", "Nonlinear_M0_M6"):
            _run(tmp_path, f"OutriggerBeams/{arm}/{place}/Runs")
            _run(tmp_path, f"OutriggerBeams/{arm}/{place}/Prepared")
    found = trial_runs.runs(tmp_path)
    assert sorted(name for name, _ in found) == ["M5 Trial 1", "M5 Trial 1 common", "M5 Trial 2", "M5 Trial 2 common"]
    assert len({saved["folder"] for _, saved in found}) == 4


@pytest.mark.parametrize("layout", ["M2", "M4", "M6"])
def test_critical_worker_requires_its_own_receipt_and_matching_command(tmp_path, monkeypatch, layout):
    from types import SimpleNamespace
    import psutil
    from components.ui import damper_review

    run = f"{layout}_Kocaeli_YX_ULS_1"
    job = "OutriggerBeamsT1_" + run
    plan = dict(PLAN, event="Kocaeli", orientation="YX")
    for area in (trial_runs.CRITICAL, trial_runs.QUEUE):
        folder = _run(tmp_path, area + "/Runs", run=job, folder=run)
        (folder / "Inputs.json").write_text(json.dumps(dict(layout=layout, plan=plan)))
    found = dict(trial_runs.runs(tmp_path))
    assert set(found) == {layout + " Final sizes", layout + " T1 critical"}
    saved = found[layout + " T1 critical"]
    receipt = tmp_path / trial_runs.CRITICAL / layout / "Launch.json"
    receipt.parent.mkdir()
    binding = dict(layout=layout, job=job, pid=123, birth=10.5)
    args = ["python.exe", "-B", str(trial_runs._CRITICAL_SCRIPT), str(tmp_path), "--worker", layout]
    worker = SimpleNamespace(name=lambda: "python.exe", create_time=lambda: 10.5, cmdline=lambda: args)
    monkeypatch.setattr(psutil, "Process", lambda pid: worker)
    control = {}
    monkeypatch.setattr(trial_runs, "read_status", lambda path: control)
    assert trial_runs.worker_note(saved).startswith("Keep")
    receipt.write_text(json.dumps(binding))
    assert trial_runs.worker_note(saved) == "Background"
    import hashlib
    main = trial_runs._CRITICAL_SCRIPT
    mirror = tmp_path / "docs/validation/20261230_REVIEW51/critical.py"
    mirror.parent.mkdir(parents=True, exist_ok=True)
    mirror.write_bytes(main.read_bytes())
    args[-4] = str(mirror)
    assert trial_runs.worker_note(saved).startswith("Keep")
    receipt.write_text(json.dumps(dict(binding, script=hashlib.sha256(main.read_bytes()).hexdigest())))
    assert trial_runs.worker_note(saved) == "Background"
    mirror.write_bytes(b"other")
    assert trial_runs.worker_note(saved).startswith("Keep")
    args[-4] = str(main)
    receipt.write_text(json.dumps(binding))
    control.update(live=True, pid=123, event="Kocaeli", orientation="YX")
    assert trial_runs.worker_note(saved) == "Background"
    for change in (dict(pid=987), dict(birth=10), dict(layout="M0"), dict(job="other")):
        receipt.write_text(json.dumps(dict(binding, **change)))
        assert trial_runs.worker_note(saved).startswith("Keep")
    receipt.write_text(json.dumps(binding))
    for index, wrong in ((-1, "M0"), (-2, "--start"), (-3, str(tmp_path.parent)), (-4, "critical.py")):
        original, args[index] = args[index], wrong
        assert trial_runs.worker_note(saved).startswith("Keep")
        args[index] = original
    control["live"] = False
    assert trial_runs.worker_note(saved) == ""
    row = {"Status": "RUNNING", "Critical": True, "Pair": "Kocaeli", "Dir": "YX"}
    assert f"{layout} T1 critical · Kocaeli YX" in damper_review._activity(tmp_path, [(layout, row)])


@pytest.mark.parametrize("layout", [f"M{i}" for i in range(7)])
def test_t3_critical_live_worker_and_queue_are_separate(tmp_path, monkeypatch, layout):
    from types import SimpleNamespace
    import psutil
    from components.ui import damper_review, trial_comparison, trial_sizes

    assert trial_runs.monitor_study("OutriggerBeamsT3")
    outputs = tmp_path.resolve()
    root = outputs / trial_runs.T3_CRITICAL
    hold = _queue(outputs, "WAITING") / "PAUSE_STARTS"
    hold.write_text("keep")
    run = f"{layout}_Loma-Prieta_XY_ULS_1"
    job = f"OutriggerBeamsT3_{run}"
    plan = dict(PLAN, event="Loma Prieta")
    for area in ("Prepared", "Runs"):
        path = _run(outputs, root / area, run=job, folder=run)
        (path / "Inputs.json").write_text(json.dumps(dict(layout=layout, plan=plan)))
        identity = dict(id=job, layout=layout, plan=plan, study="OutriggerBeamsT3")
        (path.parent / "Identity.json").write_text(json.dumps(dict(job=identity)))
    (name, saved), = trial_runs.runs(outputs)
    assert name == layout + " T3 critical" and saved["folder"] == path
    assert tuple(trial_sizes._prepared(outputs).values()) == (root / "Prepared" / job / run,)
    row = dict(layout=layout, event=plan["event"], orientation="XY", part=1, state="RUNNING")
    snapshot = dict(pid=44, runs=[row, dict(row, state="WAITING", event="Gorkha")])
    (root / "Queue.json").write_text(json.dumps(snapshot))
    assert "offline" in trial_runs._t3_summary(outputs)
    (root / "Queue.lock").write_text("44")
    args = ["python.exe", "-B", str(root / "nonlinear_run.py"), str(outputs), plan["event"], "XY",
            "--part", "1", "--layout", layout, "--place", "Critical", "--run", "--log", str(root / "Logs" / (job + ".log"))]
    worker = SimpleNamespace(name=lambda: "python.exe", create_time=lambda: 20, ppid=lambda: 44, cmdline=lambda: args)
    owner = SimpleNamespace(name=lambda: "pythonw.exe", create_time=lambda: 10, pid=44, children=lambda: [worker],
                            cmdline=lambda: ["pythonw.exe", str(root / "nonlinear_queue.py"), str(outputs), "--run"])
    monkeypatch.setattr(psutil, "Process", lambda pid: {44: owner, 55: worker}[pid])
    control = {}
    monkeypatch.setattr(trial_runs, "read_status", lambda path: control)
    note = trial_runs._t3_summary(outputs)
    assert "1 active" in note and f"Next {layout} Gorkha XY" in note
    assert trial_runs.worker_note(saved) == "Background"
    assert trial_runs.close_notice([(name, saved)]) == "You can close this monitor."
    assert trial_comparison.live_column(name, saved, "STARTING", "", "Background")[1][0] == layout + " · T3 critical"
    control.update(live=True, pid=55, updated=25, event="Loma Prieta", orientation="XY")
    assert trial_runs.worker_note(saved) == "Background"
    for ix, wrong in ((2, "nonlinear_run.py"), (3, str(outputs.parent)), (4, "Gorkha"), (5, "YX"), (7, "2"),
                      (9, "M8"), (11, "Nonlinear"), (12, "--prepare"), (14, str(root / "other.log"))):
        previous, args[ix] = args[ix], wrong
        assert trial_runs.worker_note(saved).startswith("Keep")
        args[ix] = previous
    control["updated"] = 15
    assert trial_runs.worker_note(saved).startswith("Keep")
    (root / "Queue.lock").write_text("33")
    assert "offline" in trial_runs._t3_summary(outputs)
    assert hold.read_text() == "keep" and not (root / "PAUSE_STARTS").exists()
    if layout in ("M2", "M4", "M6"):
        activity = dict(Status="RUNNING", Critical=True, T3=True, Pair="Loma Prieta", Dir="XY")
        assert name in damper_review._activity(hold.parent, [(layout, activity)])


def test_t3_diagonals_are_visible_even_when_gross_sections_match():
    from components.ui.trial_comparison import _rows
    from components.ui.trial_sizes import _wall_rows

    header = dict(geometry=dict(tw_m=.6, depth_m=1.5, ln_m=2.))
    def column(diameter):
        beams = [dict(beam=f"X6_Z{z}_gap8-10", diagonal_bars=[14, diameter], diagonal_angle_deg=24.75,
                      diagonal_hoops_mm=[16, 50, 2]) for z in (2.5, 6.5)]
        return list(_wall_rows(dict(walls=[], coupling_beams=beams), header, [], lambda z: 1 + z // 4000, []))
    rows = list(_rows([column(32), column(36), None], diagonals=True))
    detail, = (r for r in rows if r.family == "Diagonals")
    assert detail.different and detail.where == "1–2" and detail.values[-1] is None
    assert "14Ø32" in detail.values[0] and "24.75°" in detail.values[0] and "ties Ø16 @ 50" in detail.values[0]
    assert not next(r for r in rows if r.family == "Coupling beam").different


def test_t3_gorkha_no_fallback_to_earlier_comparisons(tmp_path):
    from components.ui.trial_review import _has_gorkha_comparison

    for study in ("T1", "T3"):
        folder = _run(tmp_path, f"OutriggerBeams/{study}/Critical/Runs", run=f"OutriggerBeams{study}_M5_Gorkha_XY_ULS_1")
        (folder.parent / "Finished.json").write_text("{}")
        assert not _has_gorkha_comparison(folder)
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", run="OutriggerBeamsT1_M5_Gorkha_XY_ULS_1")
    (folder.parent / "Finished.json").write_text("{}")
    assert _has_gorkha_comparison(folder)


def test_critical_reservation_blocks_common_start_and_continue_but_allows_hold(tmp_path, monkeypatch):
    root = _queue(tmp_path, "WAITING")
    critical = root.parent / "Critical"
    critical.mkdir()
    lock = critical / "Admission.lock"
    lock.touch()
    monkeypatch.setattr(trial_runs, "_queue_works", lambda path: True)
    assert trial_runs.queue_state(tmp_path)[1] == "Hold new runs"
    trial_runs.hold_queue(tmp_path, True)
    assert trial_runs.queue_state(tmp_path)[1] == ""
    job = critical / "Runs/OutriggerBeamsT1_M2_Kocaeli_YX_ULS_1"
    job.mkdir(parents=True)
    lock.unlink()
    for working in (True, False):
        monkeypatch.setattr(trial_runs, "_queue_works", lambda path: working)
        text, action = trial_runs.queue_state(tmp_path)
        assert not action and "on hold" in text and "critical" in text
        with pytest.raises(ValueError, match="critical"):
            trial_runs.hold_queue(tmp_path, False)
        assert (root / "PAUSE_STARTS").is_file()
        assert not list(job.iterdir())


def test_finished_critical_runs_do_not_hold_the_queue(tmp_path, monkeypatch):
    """The seven finished critical runs of the final sizes stay in their folder. Only an unfinished one reserves its job."""
    root = _queue(tmp_path, "WAITING")
    monkeypatch.setattr(trial_runs, "_queue_works", lambda path: False)
    job = root.parent / "Critical/Runs/OutriggerBeamsT3_M2_Kocaeli_XY_ULS_1"
    job.mkdir(parents=True)
    assert trial_runs.queue_state(tmp_path)[1] == ""
    (job / "Finished.json").write_text("{}")
    assert trial_runs.queue_state(tmp_path)[1] == "Start queue"


def test_the_queue_of_the_final_sizes_is_shown(tmp_path):
    """The user started the runs with the final sizes on 31 December 2026. Their queue replaces the Trial 1 queue in the form."""
    assert trial_runs.QUEUE == "OutriggerBeams/T3/Nonlinear_M0_M6" and trial_runs.QUEUE_NAME == "Final sizes"
    for arm, place in ((3, "Nonlinear_M0_M6"), (1, "Nonlinear_M0_M6")):
        _run(tmp_path, f"OutriggerBeams/T{arm}/{place}/Runs", run=f"OutriggerBeamsT{arm}_M5_Kobe_YX_ULS_1")
    assert sorted(name for name, _ in trial_runs.runs(tmp_path)) == ["M5 Final sizes", "M5 Trial 1 common"]


def test_console_guidance_requires_live_matching_worker(tmp_path, monkeypatch):
    from components.nonlinear_time_history import pilot_control
    import psutil
    from types import SimpleNamespace
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs",
                  control=dict(status="RUNNING", event="Gorkha", orientation="XY", updated=10))
    worker = SimpleNamespace(name=lambda: "python.exe", create_time=lambda: 1,
                             cmdline=lambda: ["python", str(folder.parents[2] / "nonlinear_run.py"),
                                              str(tmp_path), "Gorkha", "XY", "--run"])
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    monkeypatch.setattr(psutil, "Process", lambda pid: worker)
    (name, saved), = trial_runs.runs(tmp_path)
    assert trial_runs.worker_note(saved) == "Keep terminal open"
    notice = trial_runs.close_notice([(name, saved)])
    assert "Gorkha XY" in notice and "original" in notice and "minimize" in notice
    assert "monitor" in notice
    worker.name = lambda: "pythonw.exe"
    assert trial_runs.worker_note(saved) == "Background"
    assert "original" not in trial_runs.close_notice([(name, saved)])
    worker.create_time = lambda: 11
    assert trial_runs.worker_note(saved) != "Background"
    worker.create_time = lambda: 1
    worker.cmdline = lambda: ["pythonw.exe", "unrelated.py"]
    assert trial_runs.worker_note(saved) != "Background"
    monkeypatch.setattr(pilot_control, "_active", lambda path: False)
    assert not trial_runs.worker_note(saved)
    with pytest.raises(ValueError, match="separate"):
        trial_runs.check_queue_selection([folder])
    trial_runs.check_queue_selection([tmp_path / "ordinary"])


def test_b21_requires_live_supervisor_and_matching_both_pids(tmp_path, monkeypatch):
    import psutil
    from types import SimpleNamespace
    from components.nonlinear_time_history import pilot_control

    job = "OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"
    folder = _run(tmp_path, "OutriggerBeams/B21/Nonlinear/Runs", job,
                  control=dict(status="RUNNING", event="Gorkha", orientation="XY", updated=10))
    root = folder.parents[2]
    state = dict(job=job, status="NLTHA worker", child_pid=os.getpid(), pid=111)
    parent = SimpleNamespace(pid=111, name=lambda: "pythonw.exe",
                             cmdline=lambda: ["pythonw", "brace21.py", str(tmp_path), "--run"])
    worker = SimpleNamespace(name=lambda: "python.exe", create_time=lambda: 1, parent=lambda: parent,
                             cmdline=lambda: ["python", str(root / "nonlinear_run.py"), str(tmp_path),
                                              "Gorkha", "XY", "--run"])
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    monkeypatch.setattr(psutil, "Process", lambda pid: worker)
    (name, saved), = trial_runs.runs(tmp_path)
    for diff in (dict(pid=222), dict(job="other"), dict(child_pid=-1), dict(status="Stopped"), {}):
        (root.parent / "Progress.json").write_text(json.dumps(dict(state, **diff)))
        assert (trial_runs.worker_note(saved) == "Background") == (not diff)
    assert "black terminal" not in trial_runs.close_notice([(name, saved)])
    assert trial_runs._b21_background(folder)
    parent.cmdline = lambda: ["pythonw", "other.py", str(tmp_path), "--run"]
    assert trial_runs.worker_note(saved) == "Keep terminal open"


def test_terminal_warning_ends_with_original_worker(tmp_path, monkeypatch):
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs")
    (name, saved), = trial_runs.runs(tmp_path)
    assert "Keep" in trial_runs.close_notice([(name, saved)])
    (folder / "Completed.json").write_text("{}")
    assert "Keep" not in trial_runs.close_notice([(name, saved)])
    assert not trial_runs.worker_note(saved)


def test_only_bound_hidden_terminal_clears_warning(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import psutil
    from components.nonlinear_time_history import pilot_control
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs",
                  control=dict(status="RUNNING", event="Gorkha", orientation="XY", updated=10))
    root = folder.parents[2]
    worker = SimpleNamespace(name=lambda: "python.exe", create_time=lambda: 1,
                             cmdline=lambda: ["python", str(root / "nonlinear_run.py"), "Gorkha", "XY", "--run"])
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    monkeypatch.setattr(psutil, "Process", lambda pid: worker)
    (name, saved), = trial_runs.runs(tmp_path)
    receipt = tmp_path / "StudioTerminal" / f"{os.getpid()}.json"
    receipt.parent.mkdir()
    binding = dict(run_id="r", worker_created=1, hwnd=99, host_pid=102, host_created=.5, title="Trial 1")
    monkeypatch.setattr(trial_runs, "_terminal_window", lambda hwnd: (102, .5, "Trial 1", False))
    receipt.write_text(json.dumps(binding))
    assert trial_runs.worker_note(saved) == "Terminal hidden"
    notice = trial_runs.close_notice([(name, saved)])
    assert "hidden" in notice and "Keep" not in notice and "close this monitor" in notice
    for change in (dict(run_id="old"), dict(worker_created=0), dict(host_pid=103),
                   dict(host_created=.25), dict(title="Other")):
        receipt.write_text(json.dumps(dict(binding, **change)))
        assert trial_runs.worker_note(saved) == "Keep terminal open"
    receipt.write_text(json.dumps(binding))
    monkeypatch.setattr(trial_runs, "_terminal_window", lambda hwnd: (102, .5, "Trial 1", True))
    assert trial_runs.worker_note(saved) == "Keep terminal open"
    receipt.write_text("broken")
    assert trial_runs.worker_note(saved).startswith("Keep")


def test_review_binding_rejects_reused_inputs_and_missing_receipts(tmp_path):
    import hashlib
    from components.ui import trial_review
    folder = _run(tmp_path, "Study42/Trials/Runs", Completed={})
    saved = trial_runs.runs(tmp_path)[0][1]
    root = folder.parent
    (root / "Finished.json").write_text("{}")
    files = (root / "Finished.json", root / "Identity.json", folder / "Inputs.json", folder / "Completed.json")
    stamp = {p.stem.lower() + "_sha256": hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    stamp.update(job=root.name, run=folder.name)
    assert trial_review._matches(saved, stamp)
    assert not trial_review._matches(saved, dict(stamp, job="different"))
    for path in files:
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        assert not trial_review._matches(saved, stamp)
        path.write_bytes(raw)
    (root / "Finished.json").unlink()
    assert not trial_review._matches(saved, stamp)


def test_yx_review_distinguishes_screens_references_and_sampled_pmm():
    from components.ui import trial_review
    report = trial_review._report_root()
    source = trial_review._sources(report)["L5R40_M5_Kocaeli_YX_ULS_1"]
    checks, pmm = trial_review._checks(report, source)
    assert len(checks) == 34
    assert sum(r["status"] == "REVIEW" for r in checks) == 9
    assert sum(r["status"] == "WITHIN" for r in checks) == 18
    assert sum(r["status"] == "NA" for r in checks) == 1
    assert float(pmm["peak_PMM"]) == pytest.approx(1.060987639)
    assert pmm["column"] == "985" and pmm["above_one_samples"] == "5"
    with pytest.raises(ValueError):
        trial_review._checks(report, dict(source, axis="XX"))


@pytest.mark.parametrize("study, visible", [("Depth650_4000", True), ("OutriggerBeamsT1", True),
                                            ("OutriggerBeamsT2", True), ("Other", False)])
def test_shared_trial_monitor_scope(study, visible):
    assert trial_runs.monitor_study(study) is visible


_RUN_TITLES = ["Run queue · all earthquakes", "Members · strengths, bars, curves",
               "Results · final sizes", "NLTHA curves and values", "NLTHA acceptance", "Member review",
               "Interaction and joints", "Dampers M2 / M4 / M6", "All running trials",
               "Progress and individual sizes", "Earlier trials"]


def test_run_tabs_wrap_without_switching_or_rebuilding_pages():
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    try:
        style = ttk.Style(root)
        nested_layout = style.layout("TNotebook.Tab")
        host = ttk.Frame(root)
        host.place(x=0, y=0, width=1200, height=1800)
        nav = trial_runs._RunTabs(host)
        for title in _RUN_TITLES:
            nav.book.add(ttk.Frame(nav.book), text=f"  {title}  ")
        nav._populate()
        root.update()
        assert style.layout("TNotebook.Tab") == nested_layout
        assert [b["text"] for b in nav.buttons] == _RUN_TITLES
        assert nav.book.identify(3, 3) != "tab"
        events = []
        nav.book.bind("<<NotebookTabChanged>>", lambda e: events.append(e.widget.select()), add="+")
        active = nav.buttons[0]["background"]
        pages = nav.book.tabs()
        for i in (4, 10, 0):
            nav.buttons[i].invoke()
            root.update()
            assert nav.book.select() == pages[i] and nav.buttons[i]["background"] == active
        nav.book.select(pages[5])      # the monitor also selects pages from its own callbacks
        root.update()
        for across, rows in ((6, 3), (2, 6), (1, 11), (6, 3)):
            width = nav.gutter + nav.min_cell * across
            host.place_configure(width=width)
            root.update_idletasks()
            assert nav.bar.grid_size()[1] == rows
            assert nav.book.tabs() == pages and nav.book.select() == pages[5]
            assert [i for i, b in enumerate(nav.buttons) if b["background"] == active] == [5]
            assert nav.bar.winfo_reqwidth() <= width
            for button in nav.buttons:
                assert 0 < int(button["wraplength"]) <= button.winfo_width() - 20
                assert button.winfo_x() + button.winfo_width() <= width
                assert button.winfo_height() >= button.winfo_reqheight()
        assert events == [pages[i] for i in (4, 10, 0, 5)]
    finally:
        root.destroy()


def test_monitor_close_is_only_a_reader_cleanup(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk
    from components.ui import studio_hibernate, trial_gorkha
    from components.nonlinear_time_history import pilot_control

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", control=dict(status="RUNNING", stage="STEP",
                  time_s=.5, target_s=7.5, event="Gorkha", orientation="XY", updated=time.time()))
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    monkeypatch.setattr(studio_hibernate, "_hibernate_exe", lambda: "simulated")
    monkeypatch.setattr(pilot_control, "request_pause", lambda *a, **kw: pytest.fail("power or queue action"))
    def widgets(frame):
        for child in frame.winfo_children():
            yield child
            yield from widgets(child)
    try:
        mon = trial_runs.monitor(root, tmp_path)
        mon.withdraw()
        book, earlier = (w for w in widgets(mon) if isinstance(w, ttk.Notebook) and ".response_curves." not in str(w))
        assert book.tab(book.select(), "text").strip() == "Run queue · all earthquakes"
        trees = [w for w in widgets(mon) if isinstance(w, ttk.Treeview) and not any(tab in str(w) for tab in (".run_queue.", ".member_details.", ".size_results.", ".run_checks_", ".damper_results.", ".response_curves."))]
        evidence = [w for w in trees if tuple(w["columns"])[:3] == ("Member", "Check", "Basis")]
        assert len(evidence) == 2 and len(evidence[1].get_children()) == 32           # Review 63, then Review 62 as it was
        assert mon.acceptance.tree in trees and not mon.acceptance.tables
        grid, sizing, matched = (w for w in trees if w not in evidence and w is not mon.acceptance.tree)
        assert "B21" in matched["columns"]
        titles = [book.tab(t, "text").strip() for t in book.tabs()]
        assert titles == _RUN_TITLES == [button["text"] for button in mon.run_tabs.buttons]
        mon.show_gorkha()
        assert book.tab(book.select(), "text").strip() == "Earlier trials" and "M5 Gorkha XY" in earlier.tab(earlier.select(), "text")
        requested = []
        monkeypatch.setattr(trial_gorkha, "_open_pair_report", lambda parent, ext: requested.append(ext))
        buttons = {w.cget("text"): w for w in widgets(mon) if isinstance(w, ttk.Button)}
        buttons["Pair Excel"].invoke()
        buttons["Pair Word"].invoke()
        assert requested == ["xlsx", "docx"]
        assert not sizing.get_children()
        assert "Pin for comparison" in [w.cget("text") for w in widgets(mon) if isinstance(w, ttk.Button)]
        assert grid.set(str(folder), "Case") == "M5 Trial 1"
        assert "Member checks" in [w.cget("text") for w in widgets(mon) if isinstance(w, ttk.Button)]
        assert "Hibernate PC…" in [w.cget("text") for w in widgets(mon) if isinstance(w, ttk.Button)]
        mon.destroy()
        assert trial_runs.alive(folder)
        assert not (folder / "Control/PAUSE").exists()
        assert not root.tk.call("after", "info")
    finally:
        root.destroy()


def test_member_checks_opens_the_run_that_is_marked(tmp_path, monkeypatch):
    """The button went to the top of a list of all runs, whichever run was marked."""
    tk = pytest.importorskip("tkinter")
    from components.ui import trial_review

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    done = _run(tmp_path, trial_runs.QUEUE + "/Runs", run="OutriggerBeamsT3_M0_Chi-Chi_YX_ULS_1", folder="M0_Chi-Chi_YX_ULS_1", Completed={})
    live = _run(tmp_path, trial_runs.QUEUE + "/Runs", run="OutriggerBeamsT3_M2_Chi-Chi_XY_ULS_1", folder="M2_Chi-Chi_XY_ULS_1")
    for folder, layout, way in ((done, "M0", "YX"), (live, "M2", "XY")):
        card = json.loads((folder / "Inputs.json").read_text())
        card.update(layout=layout, plan=dict(card["plan"], event="Chi-Chi", orientation=way))
        (folder / "Inputs.json").write_text(json.dumps(card))
    rows = [dict(name=f.parent.name, layout=k, event="Chi-Chi", orientation=w, part=1, length_s=4., state=s)
            for f, k, w, s in ((done, "M0", "YX", "DONE"), (live, "M2", "XY", "RUNNING"))]
    rows.append(dict(name="OutriggerBeamsT3_M6_Gorkha_XY_ULS_1", layout="M6", event="Gorkha", orientation="XY", part=1, length_s=7.5, state="WAITING"))
    (tmp_path / trial_runs.QUEUE / "Queue.json").write_text(json.dumps(dict(at="now", pid=1, counts={}, runs=rows)))
    opened = []
    monkeypatch.setattr(trial_review, "show", lambda parent, name, saved: opened.append(saved["folder"]))
    try:
        mon = trial_runs.monitor(root, tmp_path)
        mon.withdraw()
        mon.show_queue()
        mon.queue_table.selection_set(done.parent.name)
        mon.member_checks()
        assert opened == [done]
        mon.show_queue()
        mon.queue_table.selection_set(live.parent.name)
        mon.member_checks()
        assert opened == [done] and mon.review_panel.filters.value("Earthquake") == "Chi-Chi" and "M2 Chi-Chi XY is still running" in mon.review_panel.note["text"]
        mon.show_queue()
        mon.queue_table.selection_set(rows[-1]["name"])
        mon.member_checks()
        assert "M6 Gorkha XY is waiting" in mon.review_panel.note["text"] and mon.review_panel.filters.value("Earthquake") == "Gorkha"
        mon.show_progress()
        mon.progress_table.focus(str(live))
        mon.progress_table.selection_set(str(live))
        mon.member_checks()
        assert "M2 Chi-Chi XY is still running" in mon.review_panel.note["text"] and opened == [done]
        mon.show_progress()
        assert {r["Bars"] for r in mon.progress_filters.keep(mon.progress_rows)} == {"unverified"}            # the small sample has no full identity
        mon.progress_filters.choose(Layout="M0")
        assert mon.progress_table.get_children() == (str(done),)
        mon.member_checks()
        assert opened == [done, done]
    finally:
        root.destroy()


def _queue(outputs, *states):
    root = outputs / trial_runs.QUEUE
    root.mkdir(parents=True)
    rows = [dict(layout=f"M{i}", event="Kobe", orientation="YX", part=1, length_s=7., state=s) for i, s in enumerate(states)]
    (root / "Queue.json").write_text(json.dumps(dict(at="now", pid=1, counts={}, runs=rows)))
    return root


def test_the_monitor_tells_what_the_queue_does(tmp_path, monkeypatch):
    assert trial_runs.queue_state(tmp_path) is None
    root = _queue(tmp_path, "DONE", "RUNNING", "STOPPED", "WAITING", "WAITING")
    monkeypatch.setattr(trial_runs, "_queue_works", lambda folder: True)
    text, action = trial_runs.queue_state(tmp_path)
    assert action == "Hold new runs" and "1 of 5 finished" in text and "1 running" in text and "2 waiting" in text and "Next: M3 Kobe YX" in text and "1 ended without a result" in text
    (root / "Published").mkdir()
    (root / "Published/final_M0_Kobe_YX_1.json").write_text("{}")
    assert "1 on GitHub" in trial_runs.queue_state(tmp_path)[0]
    trial_runs.hold_queue(tmp_path, True)
    text, action = trial_runs.queue_state(tmp_path)
    assert (root / "PAUSE_STARTS").is_file() and action == "Continue queue" and "on hold" in text and "in a row" not in text
    (root / "PAUSE_STARTS").write_text("Two runs in a row ended without a result. Look at their logs, then delete this file to go on.\n", "utf8")
    assert "on hold because two runs in a row ended without a result" in trial_runs.queue_state(tmp_path)[0]       # the hold of the queue itself says why
    trial_runs.hold_queue(tmp_path, False)
    assert not (root / "PAUSE_STARTS").exists() and trial_runs.queue_state(tmp_path)[1] == "Hold new runs"
    monkeypatch.setattr(trial_runs, "_queue_works", lambda folder: False)          # for example after a restart of the PC
    text, action = trial_runs.queue_state(tmp_path)
    assert action == "Start queue" and "does not work" in text


def test_a_run_of_the_queue_has_no_terminal_before_its_first_step(tmp_path, monkeypatch):
    root = _queue(tmp_path, "RUNNING", "WAITING")
    _run(tmp_path, trial_runs.QUEUE + "/Runs", run="OutriggerBeamsT3_M0_Kobe_YX_ULS_1", folder="M0_Kobe_YX_ULS_1")
    (name, saved), = trial_runs.runs(tmp_path)
    saved["card"].update(layout="M0", plan=dict(PLAN, event="Kobe", orientation="YX"))
    monkeypatch.setattr(trial_runs, "_queue_works", lambda folder: folder == root)
    assert trial_runs.worker_note(saved) == "Background"
    saved["card"]["layout"] = "M1"                                                 # still waiting in the queue, so somebody else started it
    assert trial_runs.worker_note(saved) == "Keep any terminal open"
    saved["card"]["layout"] = "M0"
    monkeypatch.setattr(trial_runs, "_queue_works", lambda folder: False)
    assert trial_runs.worker_note(saved) == "Keep any terminal open"


def test_a_finished_queue_needs_no_button(tmp_path, monkeypatch):
    _queue(tmp_path, "DONE", "DONE")
    monkeypatch.setattr(trial_runs, "_queue_works", lambda folder: False)
    text, action = trial_runs.queue_state(tmp_path)
    assert action == "" and "2 of 2 finished" in text


def test_only_the_program_of_the_queue_counts_as_working(tmp_path):
    root = _queue(tmp_path, "WAITING")
    assert not trial_runs._queue_works(root)
    (root / "Queue.lock").write_text(str(os.getpid()))                             # some other program got the number of a dead queue
    assert not trial_runs._queue_works(root)


def test_the_button_of_the_queue_holds_and_continues(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    folder = _queue(tmp_path, "RUNNING", "WAITING")
    monkeypatch.setattr(trial_runs, "_queue_works", lambda f: True)

    def buttons(frame):
        for child in frame.winfo_children():
            if isinstance(child, ttk.Button):
                yield child
            yield from buttons(child)
    try:
        mon = trial_runs.monitor(root, tmp_path)
        mon.withdraw()
        button, = (b for b in buttons(mon) if b.cget("text") == "Hold new runs")
        button.invoke()
        assert (folder / "PAUSE_STARTS").is_file() and button.cget("text") == "Continue queue"
        button.invoke()
        assert not (folder / "PAUSE_STARTS").exists() and button.cget("text") == "Hold new runs"
        mon.destroy()
    finally:
        root.destroy()


def test_the_form_shows_a_working_trial(tmp_path, monkeypatch):
    from components.nonlinear_time_history import pilot_control
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", control=dict(status="RUNNING", stage="STEP", time_s=.5, target_s=7.5))
    data = folder / "NONLINEAR_RC/XY"
    data.mkdir(parents=True)
    (data / "Transient_Performance.json").write_text(json.dumps(dict(physical_time_s=.5, target_time_s=7.5, intervals=200, solver_and_recovery_s=400., capture_s=80.)))
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    (name, saved), = trial_runs.runs(tmp_path)
    row = dict(zip(form.COLUMNS, form.result_row(name, saved, alive=trial_runs.alive, live=dict(peak_drift=dict(X=.001, Y=.0005)))))
    assert (row["Case"], row["Status"], row["Time s"], row["Drift X %"]) == ("M5 Trial 1", "RUNNING", "0.50 / 7.50", "0.1000")
    assert form.row_shown(tuple(row.values()), layout="M5") and not form.row_shown(tuple(row.values()), layout="M1")
    (folder / "Control/PAUSE").touch()
    assert form.result_row(name, saved, alive=trial_runs.alive)[4] == "PAUSE REQUESTED"
    monkeypatch.setattr(pilot_control, "_active", lambda path: False)
    assert form.result_row(name, saved, alive=trial_runs.alive)[4] == "Ended early"


def test_only_layouts_with_dampers_leave_the_damper_columns_open(tmp_path):
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", Failed=dict(status="STOPPED"))
    (name, saved), = trial_runs.runs(tmp_path)
    assert dict(zip(form.COLUMNS, form.result_row(name, saved, alive=trial_runs.alive)))["FVD kN"] == "no FVD"
    assert folder == saved["folder"]


def _section(kind, width, depth, bars, link, pitch, legs, cover):
    return dict(kind=kind, width_mm=str(width), depth_mm=str(depth), fck_MPa="45.0", fy_MPa="550", cover_mm=str(cover), link_mm=str(link), pitch_mm=str(pitch), tie_bar_mm="32",
                legs_y=str(legs), legs_z="3", bars=str(len(bars)), fibres_y_z_mm_area_mm2=json.dumps(bars))


def _pack():
    beam = [(y, z, 804.25) for y in (-268., 0., 268.) for z in (-403., 403.)]
    column = [(y, z, 1017.88) for y in (-576., 576.) for z in (-576., 576.)]
    return dict(steel_fy_MPa=550., sections=dict(b=_section("BEAM", 650., 1050., beam, 10., 100, 4, 25), c=_section("COLUMN", 1300., 1300., column, 12., 75, 8, 40)),
                frame_map=[dict(kind="BEAM", matched_id="b", member="7", zone="START", indices=[3]), dict(kind="COLUMN", matched_id="c", member="20", zone="", indices=[19])],
                coupling_beams=[dict(beam="X6", fck_MPa=45.)], walls=[])


def test_the_report_reads_a_bar_pack_with_and_without_the_linear_results(tmp_path):
    folder = _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", Reinforcement_Design=_pack())
    names = lambda: [t.name for t in report_tables._strengths(dict(folder=folder))]
    assert names() == ["Concrete strengths"]                                            # no governing member is known without the linear results
    linear = dict(beams=[dict(beam="7", zone="START", z_m=4., use=.9)], beams_present_bars=[], columns=[dict(segment=19, z_m=0., N_kN=20000.)],
                  columns_present_bars=[dict(column="20", use=.4)])
    (tmp_path / "OutriggerBeams/T1" / bar_pack.LINEAR).write_text(json.dumps(linear))
    assert bar_pack.linear_results(folder) == linear
    assert names() == ["Concrete strengths", "Section strengths"]


def test_a_usual_bar_design_stays_as_it_is(tmp_path):
    design = dict(beams=[], columns=[], steel_fy_MPa=550.)
    folder = _run(tmp_path, "Study42/Trials/Runs", Reinforcement_Design=design)
    assert report_tables._design(dict(folder=folder)) == design


def test_the_command_line_prints_the_same_rows(tmp_path, capsys):
    _run(tmp_path, "OutriggerBeams/T1/Nonlinear/Runs", Failed=dict(status="STOPPED"))
    trial_runs.main([str(tmp_path)])
    head, row = capsys.readouterr().out.splitlines()
    assert head.split()[:3] == ["Case", "Pair", "Dir"] and row.startswith("M5 Trial 1  Gorkha  XY")


def test_every_wall_panel_is_checked_with_the_plate_on_its_own_nodes():
    from components.ui import studio_member_groups as groups
    walls = [dict(tag=1, group="SHEAR WALL", kind="shell", sec=1, nodes=[1, 2, 3, 4]), dict(tag=2, group="SHEAR WALL", kind="shell", sec=2, nodes=[3, 4, 5, 6])]
    beam = dict(tag=20, group="COUPLING BEAM", kind="frame", sec=5, nodes=[5, 6])
    plates = [dict(tag=11, group=groups.PLATE, kind="shell", sec=3, nodes=[1, 2, 3, 4]), dict(tag=12, group=groups.PLATE, kind="shell", sec=4, nodes=[3, 4, 5, 6])]

    def named(thickness):
        sections = [dict(tag=k, t=t, name="") for k, t in enumerate(thickness, 1)] + [dict(tag=5, b=600, h=1500, name="")]
        elements = [dict(e) for e in (*walls, *plates, beam)]
        evidence = dict(element_assignments=[dict(studio_element=e["tag"], source_object="c" if e is elements[-1] else "w", studio_section=e["sec"]) for e in elements])
        groups.assign(dict(sections=sections, elements=elements), evidence, {"c"})
        return [s["name"] for s in sections[:4]]

    assert named((545., 564., 55., 36.)) == ["Shear walls · 600 mm, 545 mm of it concrete", "Shear walls · 600 mm, 564 mm of it concrete",
                                             "Steel plates in the walls · 55 mm", "Steel plates in the walls · 36 mm"]
    with pytest.raises(ValueError, match="thickness"):
        named((564., 545., 55., 36.))


@pytest.mark.parametrize("plate", ["36", "36 / 55", "28"])
def test_the_studio_dock_opens_for_every_plate(tmp_path, monkeypatch, plate):
    """The dock once knew the plate study only for a 28 mm plate, so both Studios stopped at every other building."""
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from pathlib import Path
    from types import SimpleNamespace
    from components.ui import element_sizes, opensees_studio_native as native, studio_member_groups

    app = widgets.QApplication.instance() or widgets.QApplication([])
    window = widgets.QMainWindow()
    window._beam_review = Path("Beam_M5.osmodel")
    window._gui_runs = SimpleNamespace(changed=SimpleNamespace(connect=lambda call: None), current=lambda: True)
    config = tmp_path / "Cases/M5/config.json"
    config.parent.mkdir(parents=True)
    config.write_text('{"core_trial": {}}')
    case = SimpleNamespace(can_launch_analyses=True, root=config.parent, config_path=config, payload={}, model_sha256="a" * 64)
    monkeypatch.setattr(element_sizes, "embedded_plate", lambda case: plate)
    monkeypatch.setattr(studio_member_groups, "controls", lambda window, layout: None)
    native._analysis_dock(window, case)
    assert f"{plate} mm" in window._thesis_dock.findChild(widgets.QLabel).text()
    assert app is not None


def test_the_revit_button_opens_the_file_of_the_trial_only(tmp_path, monkeypatch):
    import hashlib
    from types import SimpleNamespace
    from components.ui import element_sizes
    root, revit = tmp_path / "T1/Cases/M5", tmp_path / "T1/Revit"
    root.mkdir(parents=True)
    revit.mkdir()
    (revit / "T1_M5.ifc").write_bytes(b"geometry")
    (revit / "M5.json").write_text(json.dumps(dict(file="T1_M5.ifc", sha256=hashlib.sha256(b"geometry").hexdigest(), model_sha256="a", config_sha256="b")))
    case, opened = SimpleNamespace(root=root, model_sha256="a", config_sha256="b", payload=dict(shells=[])), []
    monkeypatch.setattr("webbrowser.open", opened.append)
    monkeypatch.setattr("components.ui.opensees_studio_module._same_case", lambda c: c)
    element_sizes.open_plated_ifc(case)
    assert opened == [revit.as_uri()]
    (revit / "T1_M5.ifc").write_bytes(b"other")
    with pytest.raises(ValueError, match="another model"):
        element_sizes.open_plated_ifc(case)


class _Process:
    def __init__(self, pid, *words):
        self.pid, self.words = pid, list(words)
        self.info = dict(pid=pid, cmdline=self.words)


def test_a_new_form_asks_the_forms_of_earlier_starts_to_close(monkeypatch):
    """Eight forms were open on 1 January 2027. Two ran a program of the day before and said "No indexed member review"."""
    import psutil

    asked, old, out = [], "components.ui.trial_runs", "C:/outputs"
    found = [_Process(1, "pythonw.exe", "-B", "46_MAIN_NLTHA_RUN.py", out), _Process(2, "pythonw.exe", "-B", "-m", old, out, "--gui"), _Process(3, "pythonw.exe", "-B", "46_MAIN_NLTHA_RUN.py", out),
             _Process(4, "pythonw.exe", "-B", "docs/nonlinear_queue.py", out, "--run"), _Process(5, "pythonw.exe", "-B", "docs/nonlinear_publish.py", out, "--watch"),
             _Process(6, "python.exe", "-m", old, out), _Process(7, "python.exe", "46_MAIN_NLTHA_RUN.py", "--list"), _Process(8, "python.exe", "37_OPENSEES_STUDIO.py"),
             _Process(9, "python.exe", "-m", "pytest", "tests/test_main_nltha_run.py"), _Process(10, "notepad.exe", "46_MAIN_NLTHA_RUN.py"), _Process(11)]
    monkeypatch.setattr(psutil, "process_iter", lambda attrs: iter(found))
    monkeypatch.setattr(trial_runs, "_ask_to_close", asked.append)
    assert trial_runs.close_earlier_forms(own=3) == [1, 2] and asked == [1, 2]


def test_only_the_program_with_the_number_replaces_earlier_forms(tmp_path, monkeypatch):
    """A test, a picture copy and Studio open the same form and close nothing."""
    from types import SimpleNamespace

    closed = []
    monkeypatch.setattr(trial_runs, "close_earlier_forms", lambda: closed.append(1))
    monkeypatch.setattr(trial_runs, "monitor", lambda *a, **k: SimpleNamespace(mainloop=lambda: None))
    trial_runs.main([str(tmp_path), "--gui"])
    assert closed == []
    trial_runs.main([str(tmp_path), "--gui", "--replace"])
    assert closed == [1]


@pytest.mark.skipif(os.name != "nt", reason="Windows closes the window")
def test_a_form_closes_itself_when_it_is_asked():
    """The window gets the same message as from its own close button. The program is not killed."""
    import subprocess
    import sys

    pytest.importorskip("tkinter")
    code = "import tkinter as tk; r=tk.Tk(); r.title('form'); tk.Toplevel(r).title('checks'); r.after(300, lambda: print('open', flush=True)); r.after(25000, r.destroy); r.mainloop(); print('closed by itself', flush=True)"
    child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        if child.stdout.readline().strip() != "open":
            pytest.skip("No Tk display")
        began = time.time()
        trial_runs._ask_to_close(child.pid)
        assert child.wait(timeout=15) == 0 and time.time() - began < 15
        assert child.stdout.read().strip() == "closed by itself"
    finally:
        child.kill()
        child.stdout.close()


def test_a_form_knows_that_its_program_was_replaced(tmp_path, monkeypatch):
    import sys
    from types import ModuleType

    file = tmp_path / "components/part.py"
    file.parent.mkdir()
    file.write_text("x = 1")
    part = ModuleType("form_part")
    part.__file__ = str(file)
    monkeypatch.setitem(sys.modules, "form_part", part)
    monkeypatch.setattr(trial_runs, "ROOT", tmp_path)
    started = time.time()
    os.utime(file, (started - 60, started - 60))
    assert not trial_runs.program_replaced(started)
    os.utime(file, (started + 60, started + 60))
    assert trial_runs.program_replaced(started)
    file.unlink()
    assert not trial_runs.program_replaced(started)


def test_an_older_form_says_so_and_offers_the_new_one(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    replaced, opened = [False], []
    monkeypatch.setattr(trial_runs, "program_replaced", lambda since: replaced[0])
    monkeypatch.setattr(trial_runs, "open_again", opened.append)
    try:
        mon = trial_runs.monitor(root, tmp_path)
        mon.withdraw()
        assert not mon.update_line.winfo_manager()
        replaced[0] = True
        mon.refresh()
        assert mon.update_line.winfo_manager() == "pack"
        text, button = mon.update_line.winfo_children()
        assert "earlier program" in text.cget("text") and button.cget("text") == "Open the new one"
        button.invoke()
        assert opened == [tmp_path]
    finally:
        root.destroy()


def test_a_proof_run_has_no_terminal_to_keep_open(tmp_path, monkeypatch):
    """The form said "Launch unverified" for the proof run of 2 January 2027. Its program stands beside the folder Proof and has no window."""
    from components.nonlinear_time_history import pilot_control
    import psutil
    from types import SimpleNamespace
    place = "OutriggerBeams/T3/Nonlinear_M0_M6/Proof/Runs"
    folder = _run(tmp_path, place, run="OutriggerBeamsT3_M5_Gorkha_XY_ULS_1", control=dict(status="RUNNING", event="Gorkha", orientation="XY", updated=10))
    queue = folder.parents[3]
    args = ["pythonw.exe", str(queue / "nonlinear_run.py"), str(tmp_path), "Gorkha", "XY", "--proof", "--run", "--log", str(queue / f"Logs/Proof_{folder.parent.name}.log")]
    worker = SimpleNamespace(name=lambda: "pythonw.exe", create_time=lambda: 1, cmdline=lambda: args, info=dict(name="pythonw.exe"))
    monkeypatch.setattr(pilot_control, "_active", lambda path: True)
    monkeypatch.setattr(psutil, "Process", lambda pid: worker)
    (name, saved), = trial_runs.runs(tmp_path)
    assert name == "M5 Proof run" and trial_runs.worker_note(saved) == "Background"
    for file in (folder / "Control").iterdir():                               # while the model is built there is no control file yet
        file.unlink()
    monkeypatch.setattr(psutil, "process_iter", lambda fields=None: [worker])
    assert trial_runs.worker_note(saved) == "Background"
    monkeypatch.setattr(psutil, "process_iter", lambda fields=None: [])
    assert trial_runs.worker_note(saved).startswith("Keep")
