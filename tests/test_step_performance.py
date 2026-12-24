"""Time and iterations of every accepted step.

[REF docs/source/components/nonlinear_time_history/step_performance.py.md]
"""
import csv
import json
import os

import pytest

from components.nonlinear_time_history import step_performance as sp


class Solver:
    """Stands in for OpenSees: only the clock, the iteration count and the norms are read."""

    def __init__(self):
        self.time, self.count = 0.0, 0

    def getTime(self):
        return self.time

    def testIter(self):
        return self.count

    def testNorm(self):
        return [1e-2, 1e-4, 1e-6, 0.0, 0.0]


def test_each_accepted_step_gets_one_row(tmp_path):
    ops, clock = Solver(), iter([0.0, 1.5, 1.7, 4.7, 5.0])
    written = []
    log = sp.StepLog(ops, tmp_path, clock=lambda: next(clock))
    accept = log.wrap(lambda: written.append(ops.time))
    ops.time, ops.count = 0.005, 2
    accept()
    ops.time, ops.count = 0.0075, 3
    accept()
    log.close()
    assert written == [0.005, 0.0075]
    rows = list(csv.DictReader((tmp_path / sp.NAME).open(encoding="utf-8")))
    assert [r["iterations"] for r in rows] == ["2", "3"]
    assert [float(r["dt_s"]) for r in rows] == pytest.approx([0.005, 0.0025])
    assert [float(r["solver_s"]) for r in rows] == pytest.approx([1.5, 3.0])
    assert [float(r["recording_s"]) for r in rows] == pytest.approx([0.2, 0.3])
    assert [float(r["last_correction"]) for r in rows] == pytest.approx([1e-4, 1e-6])


def test_a_failed_recording_is_not_logged_as_an_accepted_step(tmp_path):
    ops = Solver()
    log = sp.StepLog(ops, tmp_path)

    def broken():
        raise ValueError("not finite")

    with pytest.raises(ValueError):
        log.wrap(broken)()
    log.close()
    assert sp.read(tmp_path) == []


def test_summary_shows_where_the_time_went(tmp_path):
    with (tmp_path / sp.NAME).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(sp.COLUMNS)
        for k in range(1, 401):
            slow = k > 200
            writer.writerow([k * .005, .005, 8 if slow else 2, 1e-6, 4.0 if slow else 1.0, .2])
    table = sp.summary(tmp_path, window_s=1.0)
    assert [r["from_s"] for r in table] == [0.0, 1.0]
    assert [r["steps"] for r in table] == [200, 200]
    assert [r["mean_iterations"] for r in table] == [2.0, 8.0]
    assert [r["most_iterations"] for r in table] == [2, 8]
    assert table[1]["solver_s_per_step"] == pytest.approx(4.0)
    assert table[1]["share_of_time_percent"] == pytest.approx(100 * 840 / 1080, abs=.05)


def test_a_row_that_is_still_being_written_is_left_out(tmp_path):
    (tmp_path / sp.NAME).write_text(",".join(sp.COLUMNS) + "\n0.005,0.005,2,1e-6,1.0,0.2\n0.01,0.0", encoding="utf-8")
    assert len(sp.read(tmp_path)) == 1


def test_older_runs_without_the_file_give_an_empty_summary(tmp_path):
    assert sp.summary(tmp_path) == []
    assert sp.sentence(tmp_path) == ""


@pytest.mark.parametrize("strict", [False, True])
def test_a_run_from_the_main_gui_uses_the_fast_cores(tmp_path, monkeypatch, strict):
    """The main GUI and the batch start this file with --config. The run pins itself before it builds the model."""
    from components.nonlinear_time_history import batch_execution, building_exploratory

    order, config = [], tmp_path / "config.json"
    config.write_text(json.dumps(dict(convergence_tolerance=1e-5)), encoding="utf-8")
    monkeypatch.setattr(batch_execution, "use_fast_cores", order.append)
    monkeypatch.setattr(building_exploratory, "run", order.append)
    building_exploratory.main(["--config", str(config), *(["--strict-tolerance"] if strict else [])])
    assert order[0] == os.getpid()
    assert order[1]["convergence_tolerance"] == (1e-7 if strict else 1e-5)


def test_sentence_names_the_slowest_part(tmp_path):
    test_summary_shows_where_the_time_went(tmp_path)
    text = sp.sentence(tmp_path)
    assert text == "5.0 iterations per step on average, 8 at most. 2.5 s solving and 0.2 s recording per step."
