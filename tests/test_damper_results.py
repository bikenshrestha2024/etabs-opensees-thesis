"""Dampers tab: one line for each run, storey and direction, with force and stroke as two limits. [REF docs/source/components/ui/damper_results.py.md]"""
from concurrent.futures import ThreadPoolExecutor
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
    data = dict(Dampers=_rows(saved_run(tmp_path)), Response=[dict(run="M6 Kobe XY", bars="new")])
    first, second = tab.rows(data)
    assert first["Storey"] == "25" and first["Force D/C"] == "0.77" and first["Stroke D/C"] == "0.18" and first["Result"] == "PASS"      # the highest ratio comes first
    assert first["Bars"] == "latest" and second["Recorded force (kN)"] == "1,500" and second["Design stroke (mm)"] == "29.5"


def test_one_limit_over_fails_the_line(tmp_path):
    row = _rows(saved_run(tmp_path))[0] | dict(stroke_use="1.2")
    assert tab.rows(dict(Dampers=[row], Response=[]))[0]["Result"] == "FAIL"


def test_the_words_explain_both_limits():
    text = tab.MEANING
    assert all(word in text for word in ("two separate limits", "3,000 kN", "125 mm", "1.277", "ASCE 7-22 §18.2.4.6, p. 207", "assumption"))


@pytest.mark.parametrize("view", tab.VIEWS)
def test_every_drawing_has_a_legend_in_each_part(tmp_path, view):
    folder = saved_run(tmp_path)
    figure = tab.figure(view, _rows(folder), damper_response.loops(folder), "3")
    assert figure.axes and all(ax.get_legend() for ax in figure.axes)
    assert all(ax.get_xlabel() and ax.get_ylabel() for ax in figure.axes)


@pytest.mark.skipif(os.environ.get("NO_TK") == "1", reason="no screen")
def test_the_tab_draws_the_loop_of_the_marked_line(tmp_path, monkeypatch):
    folder = saved_run(tmp_path / "run")
    data = dict(Dampers=_rows(folder), Response=[dict(run="M6 Kobe XY", bars="new")])
    monkeypatch.setattr(size_results, "read", lambda place: data)
    monkeypatch.setattr(size_results, "case_folder", lambda outputs, run: folder)
    root = tk.Tk()
    root.withdraw()
    try:
        with ThreadPoolExecutor(1) as pool:
            made = tab.DamperResults(ttk.Notebook(root), tmp_path, pool)
            made.open()
            for _ in range(200):
                root.update()
                if made.drawn:
                    break
                root.after(20)
        assert len(made.grid.get_children()) == 2 and made.chosen() == "M6 Kobe XY"
        assert made.damper.get() == "3" and made.drawn == (tab.VIEWS[0], "M6 Kobe XY", "3")
    finally:
        root.destroy()
