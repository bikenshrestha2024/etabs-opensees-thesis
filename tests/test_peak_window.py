"""Short nonlinear trials around the largest ground acceleration of a pair."""
import json
from pathlib import Path

import numpy as np
import pytest

from components.nonlinear_time_history import building_exploratory as solver
from components.nonlinear_time_history import damped_outrigger as d
from components.nonlinear_time_history import peak_window as w

ROOT = Path(__file__).resolve().parents[1]


def _record(peak_s, dt=.01, length=40.):
    t = np.arange(round(length / dt) + 1) * dt
    return .05 * np.sin(2 * np.pi * t / 1.3) + .4 * np.exp(-((t - peak_s) / .05) ** 2), dt, "g"


def test_window_starts_before_the_first_peak_and_ends_after_the_later_one():
    found = w.peak_window([_record(12.), _record(13.5)])
    assert found["peak_s"] == pytest.approx([12., 13.5], abs=.02)
    assert 9.5 <= found["start_s"] <= 10. and found["start_s"] + found["duration_s"] == pytest.approx(16.5, abs=.02)
    # It starts where both accelerations are small, so the building is not jolted.
    first = [abs(r[0][round(found["start_s"] / .01)]) for r in (_record(12.), _record(13.5))]
    assert max(first) < .02


def test_window_stays_inside_the_record():
    found = w.peak_window([_record(1.), _record(38.)])
    assert found["start_s"] == 0. and found["duration_s"] == 40.


def test_solver_cuts_the_same_piece_from_both_records():
    a, b = _record(12.), _record(13.5)
    cut = solver.window_records([a, b], 10.)
    assert [len(r[0]) for r in cut] == [3001, 3001]
    assert cut[0][0][200] == a[0][1200] and cut[1][0][0] == b[0][1000]
    assert solver.window_records([a, b], 0.)[0][0] is a[0]
    for wrong in (-1., 40., float("nan")):
        with pytest.raises(ValueError, match="start"):
            solver.window_records([a, b], wrong)


def test_a_late_start_is_never_a_full_record():
    pair = [dict(duration=40., dt=.01)] * 2
    assert d.analysis_clock(*pair, 0., .005) == (.005, 8000, 40., 40.)
    dt, steps, end, full = d.analysis_clock(*pair, 100., .005, 10.)
    assert (end, full) == (30., 40.)


def test_a_late_start_needs_a_duration_and_the_nonlinear_building():
    base = dict(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC")
    assert d.make_plan(**base)["start_s"] == 0.
    assert d.make_plan(**base, start_s=2.5, duration_s=7.)["start_s"] == 2.5
    for wrong in (dict(start_s=2.5), dict(start_s=-1., duration_s=7.), dict(start_s=2.5, duration_s=7., level="ELASTIC_TOWER")):
        with pytest.raises(ValueError, match="start"):
            d.make_plan(**{**base, **wrong})


def test_peak_window_reaches_the_solver_from_both_command_lines(tmp_path, monkeypatch):
    from components.model import run_all_checks as runner
    from components.ui import opensees_studio_run_all as window

    line = window.command(tmp_path, None, stages=["NLTHA_RC"], states=["ULS"], history_state="ULS", events=["Kobe"], orientation="XY",
                          duration=0, workers=1, update_code=False, peak_window=True)
    assert "--peak-window" in line
    job, = [j for j in runner.make_jobs(tmp_path, tmp_path, stages=["NLTHA_RC"], states=["ULS"], events=["Kobe"], orientations=("XY",), peak_window=True)
            if j["stage"] == "NLTHA_RC"]
    assert "--peak-window" in job["command"]


def test_finished_peak_trials_are_left_out_of_a_new_queue_and_old_full_runs_still_count(tmp_path, monkeypatch):
    from components.ui import studio_damped_nltha as form

    base = dict(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC")
    old = {k: v for k, v in d.make_plan(**base).items() if k not in ("start_s", "peak_window")}
    (start, length), *_ = w.pieces("Kobe", "XY")
    near = dict(d.make_plan(**base, peak_window=True), start_s=start, duration_s=length)
    earlier = dict(near, start_s=1.7, duration_s=5.9)                    # the same choice, made when the pair had another interval
    full = dict(status="COMPLETED_FULL_RECORD")
    trial = dict(status="COMPLETED_TRUNCATED_TRIAL")
    for plan, result, wanted, left in ((old, full, {}, 0), (near, trial, dict(peak_window=True), 0), (near, trial, {}, 1), (earlier, trial, dict(peak_window=True), 1),
                                       (old, full, dict(peak_window=True), 1)):
        monkeypatch.setattr(form.runner, "saved_runs", lambda *_: [dict(folder=tmp_path, card=dict(plan=plan, config_sha256="c"), result=result)])
        monkeypatch.setattr(form, "_current_inputs", lambda *_: dict(config_sha256="c", design_hash=None))
        (tmp_path / "Completed.json").write_text("{}")
        jobs = [dict(name="M0", root=tmp_path, model_sha256="m", plan=d.make_plan(**base, **wanted))]
        assert len(form.still_needed(jobs, alive=lambda _: False)) == left


def test_the_queue_command_and_the_figure_title_name_the_peak_window(tmp_path):
    from components.nonlinear_time_history import result_book
    from components.ui import studio_damped_nltha as form

    base = dict(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC")
    job = dict(root=tmp_path, model_sha256="m", plan=d.make_plan(**base, peak_window=True))
    assert "--peak-window" in form.job_command(job)
    plan = dict(job["plan"], start_s=1.7, duration_s=5.9)
    title = result_book._title(dict(plan=plan, result=dict(status="COMPLETED_TRUNCATED_TRIAL"), complete=False, time=[0., 5.9]))
    assert "1.7 to 7.6 s of the record" in title and "first" not in title


def _pair_with(row, scale=1.0):
    """Two quiet records with only the peaks of a studied pair."""
    dt = row["dt_s"]
    out = []
    for at, size in zip(row["peak_s"], row["peak_g"]):
        values = np.zeros(round(60 / dt))
        values[round(at / dt)] = -size * scale
        out.append((values, dt, "g"))
    return out


@pytest.mark.parametrize("event", sorted(w.STUDIED))
def test_a_studied_pair_gets_its_own_window_in_both_directions(event):
    row = w.STUDIED[event]
    for pair in (_pair_with(row), _pair_with(row)[::-1]):
        for order in ("XY", "YX"):
            for part, (start, length) in enumerate(w.pieces(event, order), 1):
                found = w.peak_window(pair, orientation=order, part=part)
                assert (found["start_s"], found["duration_s"], found["studied"]) == (start, length, event)
                assert abs(start / row["dt_s"] - round(start / row["dt_s"])) < 1e-6, "the piece starts on a sample"
    first, *later = w.pieces(event, "XY")
    assert all(first[0] + first[1] <= start for start, _ in later), "a later piece does not repeat the first one"


def test_only_a_studied_pair_has_a_second_piece():
    other = _pair_with(w.STUDIED["Hector Mine"], scale=1.05)
    assert w.pieces("Another pair", "XY") == () and w.parts("Another pair", "XY") == 1
    with pytest.raises(ValueError, match="piece"):
        w.peak_window(other, part=2)
    with pytest.raises(ValueError, match="part"):
        d.make_plan(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", peak_part=2)


def test_the_queue_runs_every_piece_once(tmp_path):
    from components.ui import studio_damped_nltha as form

    options = dict(limit_state="ULS", level="NONLINEAR_RC", peak_window=True)
    jobs = form.make_jobs([("M0", tmp_path, "m")], list(w.STUDIED), ("XY", "YX"), options)
    assert len(jobs) == sum(w.parts(e, o) for e in w.STUDIED for o in ("XY", "YX")) > 16
    assert all(form.job_command(j)[form.job_command(j).index("--peak-part") + 1] == str(j["plan"]["peak_part"]) for j in jobs)
    assert len(form.make_jobs([("M0", tmp_path, "m")], ["Kobe"], ("XY",), dict(options, peak_window=False))) == 1


def test_a_pair_with_other_peaks_keeps_the_general_rule():
    row = w.STUDIED["Hector Mine"]
    found = w.peak_window(_pair_with(row, scale=1.05))
    assert found["studied"] is None and found["start_s"] != w.pieces("Hector Mine", "XY")[0][0]
    assert found["start_s"] + found["duration_s"] == pytest.approx(max(row["peak_s"]) + w.AFTER_S)


def test_the_pieces_are_those_of_the_published_study():
    import json
    from pathlib import Path

    plan = json.loads((Path(__file__).parents[1] / w.STUDY / "Intervals.json").read_text(encoding="utf-8"))["intervals"]
    listed = {}
    for row in plan:
        listed.setdefault((row["event"], row["order"]), []).append((row["start_s"], row["duration_s"]))
    assert listed == {(e, o): list(w.pieces(e, o)) for e in w.STUDIED for o in ("XY", "YX")} and len(w.STUDIED) == 8


def test_the_run_order_holds_every_piece_once_and_is_that_of_the_published_study():
    every = {(event, order, n + 1) for event in w.STUDIED for order in ("XY", "YX") for n in range(w.parts(event, order))}
    assert len(w.RUN_ORDER) == len(every) and set(w.RUN_ORDER) == every
    plan = json.loads((ROOT / w.STUDY / "Intervals.json").read_text(encoding="utf-8"))["intervals"]
    assert [(p["event"], p["order"], p["part"]) for p in sorted(plan, key=lambda p: p["rank"])] == list(w.RUN_ORDER)
    assert w.rank(*w.RUN_ORDER[0]) == 1 and w.rank("Another pair", "XY", 1) > len(every)


def test_a_quick_check_queue_starts_with_the_piece_that_shows_most():
    from components.ui import studio_damped_nltha as ui

    events = [*w.STUDIED, "Another pair"]
    options = dict(level="NONLINEAR_RC", limit_state="ULS", peak_window=True)
    jobs = ui.make_jobs([("M1", ROOT, "a"), ("M2", ROOT, "b")], events, ("XY", "YX"), options)
    listed = [(j["plan"]["event"], j["plan"]["orientation"], j["plan"]["peak_part"]) for j in jobs]
    assert listed[::2][:-2] == list(w.RUN_ORDER) and [x[0] for x in listed[-4:]] == ["Another pair"] * 4
    assert [j["name"] for j in jobs[:4]] == ["M1", "M2"] * 2                         # all layouts of one piece before the next piece
    full = ui.make_jobs([("M1", ROOT, "a")], events[:2], ("XY",), options | dict(peak_window=False))
    assert [j["plan"]["event"] for j in full] == events[:2]


def test_the_quick_check_differs_from_the_full_records_only_by_its_seconds():
    from components.ui import studio_damped_nltha as ui

    assert {k for k in ui.ALL_NONLINEAR if ui.ALL_NONLINEAR[k] != ui.QUICK_CHECK[k]} == {"Seconds (0 = full)"}
    assert ui.QUICK_CHECK["Seconds (0 = full)"] == ui.PEAK and ui.QUICK_CHECK.keys() == ui.ALL_NONLINEAR.keys()
    assert all((ui.peak_times_folder() / name).is_file() for name in ("Peak_Times_and_Intervals.xlsx", "Peak_Times_and_Intervals.docx", "Intervals.json"))


def test_studio_quick_cli_schedules_all_published_intervals_in_rank_order(tmp_path, monkeypatch):
    from components.ui import studio_damped_nltha as form
    cases = [(f"M{i}", tmp_path / f"M{i}", str(i)) for i in range(7)]
    monkeypatch.setattr(form, "layout_cases", lambda *_: cases)
    queued = []
    monkeypatch.setattr(form, "still_needed", lambda jobs: queued.extend(jobs) or [])
    assert form.main([str(tmp_path), "--peak-window", "--dry-run"]) == 0
    assert [(j["plan"]["event"], j["plan"]["orientation"], j["plan"]["peak_part"], j["name"])
            for j in queued] == [(*piece, name) for piece in w.RUN_ORDER for name, *_ in cases]
    assert all(j["plan"]["reinforcement"] == "DESIGNED" for j in queued)


def test_peak_guard_refuses_changed_motion_or_undefined_piece(tmp_path):
    event, order, part = w.RUN_ORDER[0]
    row = next(r for r in json.loads((ROOT / w.STUDY / "Intervals.json").read_bytes())["intervals"] if r["rank"] == 1)
    bad = tmp_path / "wrong.txt"
    bad.write_text("wrong")
    records = [dict(event=event, component=c, source=bad, source_sha256=row["record_sha256"][c]) for c in "AB"]
    with pytest.raises(ValueError, match="Changed or reversed"):
        w.published_piece(event, order, part, records)
    with pytest.raises(ValueError, match="Changed or reversed"):
        w.published_piece(event, order, part, records[::-1])
    with pytest.raises(ValueError, match="No unique published"):
        w.published_piece(event, order, 2, records)
