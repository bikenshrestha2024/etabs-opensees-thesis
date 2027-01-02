"""Curves tab: every result of one nonlinear run, and the list of the results that codes and papers ask for. [REF docs/source/components/ui/response_curves.py.md]"""
from concurrent.futures import ThreadPoolExecutor
import os
import tkinter as tk
from tkinter import ttk

import pytest

from components.nonlinear_time_history import result_book
from components.ui import response_curves as tab, size_results
from tests.test_result_book import _nonlinear


def _case(folder):
    place = _nonlinear(folder, rows=40)
    (place / "Base_Motion_Audit.csv").write_text("time_s,ground_X_m_s2,ground_Y_m_s2\n" + "\n".join(f"{.01 * k},{.5 * (-1) ** k},{.2 * (-1) ** k}" for k in range(40)), encoding="utf-8-sig")
    return folder


def test_the_scale_factor_is_one_and_fits_the_code_range():
    found = tab.records()
    assert len(found) == 16
    for r in found.values():
        assert float(r["factor_taken"]) == 1 and .33 <= float(r["factor_still_needed"]) <= 3 and abs(float(r["mean_record_over_target"]) - 1) < .05


def test_each_direction_names_its_component():
    rows = dict((item, value) for _, item, value, _ in tab.scale_rows("Kobe", "YX"))
    assert rows["Record in X"].startswith("component B") and rows["Record in Y"].startswith("component A") and rows["Scale factor taken"] == "1.00 in X and in Y"


def test_every_required_result_has_its_source_and_its_place():
    names = {name for name, _ in tab.CURVES}
    rows = tab.required()
    assert len(rows) >= 20
    for r in rows:
        assert r["result"] and r["source"] and r["place"], r
        assert r["curve"] in names or r["curve"] == "", r["curve"]
        assert r["state"] in ("Shown", "Open")
    assert {r["curve"] for r in rows} >= {tab.EARTHQUAKE, "Energy balance", "Damper force, displacement and velocity", "Peak storey drift at the floor edges"}


def test_values_come_from_the_histories(tmp_path):
    run = result_book.load_run(_case(tmp_path))
    found = {(group, item): value for group, item, value, _ in tab.values(run)}
    assert found["Movement", "Top storey displacement X"] == "390 mm at 0.39 s" and found["Force", "Largest base shear Y"] == "0 kN at 0.39 s"
    assert found["Movement", "Largest storey drift X"] == "39.00 % in storey 1, limit 2.5 %"


@pytest.mark.parametrize("name", [tab.EARTHQUAKE, tab.TOP, tab.BASE, "Peak floor displacement"])
def test_a_curve_has_a_legend_and_names_on_its_axes(tmp_path, name):
    figure = tab.figure(name, result_book.load_run(_case(tmp_path)))
    assert figure.axes and all(ax.get_legend() and ax.get_xlabel() and ax.get_ylabel() for ax in figure.axes)


def test_layouts_are_compared_within_one_earthquake():
    figure = tab.figure("M0 to M6: storey drift", dict(plan=dict(event="Northridge", orientation="XY")))
    assert len(figure.axes) == 2 and len(figure.axes[0].get_legend().get_texts()) == 8                  # seven layouts and the limit
    assert tab.figure("M0 to M6: storey drift", dict(plan=dict(event="Nowhere", orientation="XY"))) is None


@pytest.mark.skipif(os.environ.get("NO_TK") == "1", reason="no screen")
def test_the_tab_draws_the_marked_run(tmp_path, monkeypatch):
    row = dict(run="M0 Kobe XY", layout="M0", event="Kobe", direction="XY", part="1", bars="new", highest_use=".5", top_X_mm="1", top_Y_mm="2")
    monkeypatch.setattr(size_results, "read", lambda place: dict(Response=[row]))
    case = _case(tmp_path)
    monkeypatch.setattr(size_results, "case_folder", lambda outputs, run: case)
    root = tk.Tk()
    root.withdraw()
    try:
        with ThreadPoolExecutor(1) as pool:
            made = tab.ResponseCurves(ttk.Notebook(root), tmp_path, pool)
            made.open()
            for _ in range(300):
                root.update()
                if made.drawn:
                    break
                root.after(20)
        assert made.drawn == ("M0 Kobe XY", tab.CURVES[0][0]) and made.chosen() == "M0 Kobe XY" and made.values.get_children()
        line = next(k for k in made.list.get_children() if made.list.item(k)["values"][4] == tab.TOP)
        made.list.selection_set(line)
        root.update()
        assert made.curve.get() == tab.TOP
    finally:
        root.destroy()
