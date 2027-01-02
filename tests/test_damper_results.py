"""Dampers tab: one line for each run, storey and direction, with force and stroke as two limits. [REF docs/source/components/ui/damper_results.py.md]"""
from concurrent.futures import Future, ThreadPoolExecutor
import os
import tkinter as tk
from tkinter import ttk

import pytest

from components.nonlinear_time_history import damper_response
from components.ui import damper_results as tab, size_results
from tests.test_damper_response import saved_run


def _rows(folder):
    return [dict({k: str(v) for k, v in r.items()}, run=f"{r['layout']} {r['event']} {r['direction']}") for r in damper_response.rows(folder)]


def test_force_and_stroke_stand_in_one_line(tmp_path):
    raw = _rows(saved_run(tmp_path))
    data = dict(Dampers=raw, Response=[dict(raw[0], bars="new")])
    first, second = tab.rows(data)
    assert first["Storey"] == "25" and first["Force D/C"] == "0.77" and first["Stroke D/C"] == "0.18" and first["Result"] == "PASS"      # the highest ratio comes first
    assert first["Bars"] == "latest" and second["Recorded force (kN)"] == "1,500" and second["Design stroke (mm)"] == "29.5"


def test_one_limit_over_fails_the_line(tmp_path):
    row = _rows(saved_run(tmp_path))[0] | dict(stroke_use="1.2")
    assert tab.rows(dict(Dampers=[row], Response=[]))[0]["Result"] == "FAIL"


def test_one_open_limit_cannot_mask_an_excess_or_plot_as_zero(tmp_path):
    row = _rows(saved_run(tmp_path))[0]
    first = dict(row, part="1", stroke_use="", force_use="1.52")
    second = dict(row, part="2", stroke_use="0.3", force_use="-0.1")
    lines = tab.rows(dict(Dampers=[first, second], Response=[dict(run=row["run"], bars="new")]))
    assert [x["Result"] for x in lines] == ["FAIL", "Open"]
    fig = tab.figure(tab.VIEWS[3], [first, second])
    assert len(fig.axes[0].get_xticklabels()) == 2 and fig.axes[0].get_ylim()[1] > 1.52
    for ax, expected in zip(fig.axes, (1.52, .3)):
        assert [p.get_height() for p in ax.patches] == [expected]


def test_ambiguous_damper_schedule_and_duplicate_groups_stay_open(tmp_path):
    row = _rows(saved_run(tmp_path))[0]
    complete = dict(row, bars="new")
    assert tab.rows(dict(Response=[complete], Dampers=[row]))[0]["Result"] == "PASS"
    for responses in ([complete, dict(complete, bars="earlier")], [dict(complete, direction="YX")],
                      [complete, dict(complete, run="repeat")], []):
        result, = tab.rows(dict(Response=responses, Dampers=[row]))
        assert result["Result"] == "Open" and result["Bars"] == "—"
    assert all(r["Result"] == "Open" for r in tab.rows(dict(Response=[complete], Dampers=[row, row])))


def test_the_words_explain_both_limits():
    text = tab.MEANING
    assert all(word in text for word in ("two separate limits", "3,000 kN", "125 mm", "1.277", "ASCE 7-22 §18.2.4.6, p. 207", "assumption"))


@pytest.mark.parametrize("view", tab.VIEWS)
def test_every_drawing_has_a_legend_in_each_part(tmp_path, view):
    folder = saved_run(tmp_path)
    figure = tab.figure(view, _rows(folder), damper_response.loops(folder), "3")
    assert figure.axes and all(ax.get_legend() for ax in figure.axes)
    assert all(ax.get_xlabel() and ax.get_ylabel() for ax in figure.axes)


@pytest.fixture(scope="module")
def comparison_root():
    if os.environ.get("NO_TK") == "1":
        pytest.skip("no screen")
    root = tk.Tk()
    root.withdraw()
    try:
        yield root
    finally:
        root.destroy()


@pytest.fixture
def comparison(tmp_path, monkeypatch, comparison_root):
    latest = _rows(saved_run(tmp_path / "run"))
    earlier = dict(latest[0], layout="M2", run="M2 Kobe XY", force_use="0.9")
    data = dict(Dampers=[earlier, *latest], Response=[dict(earlier, bars="earlier"), dict(latest[0], bars="new")])
    monkeypatch.setattr(size_results, "read", lambda place: data)
    monkeypatch.setattr(size_results, "case_folder", lambda outputs, run: None)
    book = ttk.Notebook(comparison_root)
    try:
        made = tab.DamperResults(book, tmp_path, None)
        made.view.set(tab.VIEWS[3])
        made.open()
        comparison_root.update()
        yield comparison_root, made, latest[0]
    finally:
        book.destroy()


def test_comparison_uses_only_visible_rows_at_full_precision(comparison):
    root, made, lower = comparison
    made.filters.choose(Bars="latest", Storey="13")
    root.update()
    assert len(made.shown) == 1
    assert made.filters.value("Bars") == "Line bars"
    assert made.grid.set(made.grid.get_children()[0], "Bars") == "Line bars"
    for axis, key in zip(made.canvas.figure.axes, ("force_use", "stroke_use")):
        assert [bar.get_height() for bar in axis.patches] == [float(lower[key])]


def test_empty_filter_invalidates_earlier_curves(comparison, tmp_path):
    root, made, _ = comparison
    previous, ticket = made._marked(), made.ticket
    assert made.canvas and made.drawn
    made.filters.choose(Bars="earlier", Storey="25")
    root.update()
    assert not made.shown and made.canvas is None and made.drawn is None
    completed = Future()
    completed.set_result(damper_response.loops(tmp_path / "run"))
    made._wait(completed, ticket, previous)
    assert made.canvas is None and not made.held


def test_unavailable_history_clears_the_previous_plot(comparison):
    _, made, _ = comparison
    assert made.canvas and made.drawn
    made.view.set(tab.VIEWS[0])
    made.show()
    assert made.canvas is None and made.drawn is None
    assert made.note.cget("text") and made.chosen()


def test_empty_history_leaves_no_curve_or_usable_selector(comparison):
    _, made, _ = comparison
    made.view.set(tab.VIEWS[0])
    made.show()
    completed = Future()
    completed.set_result({})
    made._wait(completed, made.ticket, made._marked())
    assert made.drawn is None and not made.held
    assert made.dampers.instate(["disabled"]) and made.note.cget("text")


def test_the_tab_draws_the_loop_of_the_marked_line(tmp_path, monkeypatch, comparison_root):
    folder = saved_run(tmp_path / "run")
    raw = _rows(folder)
    data = dict(Dampers=raw, Response=[dict(raw[0], bars="new")])
    monkeypatch.setattr(size_results, "read", lambda place: data)
    monkeypatch.setattr(size_results, "case_folder", lambda outputs, run: folder)
    root = comparison_root
    book = ttk.Notebook(root)
    try:
        with ThreadPoolExecutor(1) as pool:
            made = tab.DamperResults(book, tmp_path, pool)
            made.open()
            for _ in range(200):
                root.update()
                if made.drawn:
                    break
                root.after(20)
        assert len(made.grid.get_children()) == 2 and made.chosen() == "M6 Kobe XY"
        assert made.damper.get() == "3" and made.drawn == (tab.VIEWS[0], "M6 Kobe XY", "3")
    finally:
        book.destroy()
