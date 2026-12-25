"""Short nonlinear trials around the largest ground acceleration of a pair."""
import numpy as np
import pytest

from components.nonlinear_time_history import building_exploratory as solver
from components.nonlinear_time_history import damped_outrigger as d
from components.nonlinear_time_history import peak_window as w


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
    near = dict(d.make_plan(**base, peak_window=True), start_s=1.7, duration_s=5.9)
    full = dict(status="COMPLETED_FULL_RECORD")
    trial = dict(status="COMPLETED_TRUNCATED_TRIAL")
    for plan, result, wanted, left in ((old, full, {}, 0), (near, trial, dict(peak_window=True), 0), (near, trial, {}, 1),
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
        found = w.peak_window(pair)
        assert (found["start_s"], found["duration_s"], found["studied"]) == (row["start_s"], row["duration_s"], event)
    assert row["start_s"] < min(row["peak_s"]) and max(row["peak_s"]) < row["start_s"] + row["duration_s"], "both ground peaks are inside"
    assert abs(row["start_s"] / row["dt_s"] - round(row["start_s"] / row["dt_s"])) < 1e-6, "the piece starts on a sample"


def test_a_pair_with_other_peaks_keeps_the_general_rule():
    row = w.STUDIED["Hector Mine"]
    found = w.peak_window(_pair_with(row, scale=1.05))
    assert found["studied"] is None and found["start_s"] != row["start_s"]
    assert found["start_s"] + found["duration_s"] == pytest.approx(max(row["peak_s"]) + w.AFTER_S)


def test_the_eight_windows_together_take_44_seconds():
    assert len(w.STUDIED) == 8 and sum(r["duration_s"] for r in w.STUDIED.values()) == pytest.approx(44.1)
