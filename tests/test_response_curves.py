"""Curves tab: every result of one nonlinear run, and the list of the results that codes and papers ask for. [REF docs/source/components/ui/response_curves.py.md]"""
from concurrent.futures import Future, ThreadPoolExecutor
from hashlib import sha256
import json
import os
import shutil
import tkinter as tk
from tkinter import ttk

import numpy as np
import pytest

from components.nonlinear_time_history import result_book
from components.ui import response_curves as tab, run_queue, size_results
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
    with pytest.raises(ValueError):
        tab.components("unknown")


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


def test_earthquake_uses_both_axes_and_exact_saved_window(tmp_path):
    run = result_book.load_run(_case(tmp_path))
    run["plan"]["start_s"] = 5.43
    figure = tab.figure(tab.EARTHQUAKE, run)
    for ax, magnitude in zip(figure.axes, (.5, .2)):
        np.testing.assert_array_equal(ax.lines[0].get_xdata(), run["time"])
        assert ax.lines[0].get_ydata()[-1] == pytest.approx(-magnitude / tab.GRAVITY_M_S2)
    audit = run["data"] / "Base_Motion_Audit.csv"
    audit.write_text(audit.read_text(encoding="utf-8-sig").replace("0.39,", "0.391,"), encoding="utf-8")
    assert tab.figure(tab.EARTHQUAKE, run) is None


def test_elapsed_and_record_time_moment_axis_and_device_travel(tmp_path):
    run = result_book.load_run(_case(tmp_path))
    run["time"] = t = np.arange(40) * .0025
    run["plan"]["start_s"] = 5.43
    run["forces"] = {"S1_total_MX_kNm": 1000 * t, "S1_total_MY_kNm": 5000 + 1e6 * t, "time_s": t}
    run["dampers"] = [("D1", t, t, t * 1000)]
    found = {item: value for _, item, value, _ in tab.values(run)}
    assert "0.0975 s" in found["Top storey displacement X"] and "5.5275 s" in found["Top storey displacement X"]
    assert found["Largest ΔM about Y (X loading)"].startswith("98 MN")
    assert found["Largest terminal travel"] == "97.5 mm"
    assert "about Y" in tab.figure(tab.BASE, run).axes[2].get_ylabel()
    assert "Absolute" in tab.figure(tab.TOP, run).axes[4].get_ylabel()


def test_saved_check_precision_and_duplicate_suppression():
    data = size_results.read(size_results.FOLDER)
    row = next(r for r in tab._lines(data) if r["run"] == "OutriggerBeamsT3_M3_Northridge_XY_ULS_1")
    assert row["Highest D/C"] == "0.81528"
    response = next(r for r in data["Response"] if r["run"] == row["run"])
    assert not tab._lines(dict(Response=[response, response], Checks=[]))
    assert tab._lines(dict(Response=[response], Checks=[]))[0]["Highest D/C"] == "—"


def test_finished_histories_must_match_schedule_and_matched_pair(tmp_path, monkeypatch):
    case = tmp_path / "Runs" / "result" / "case"
    case.mkdir(parents=True)
    row = dict(run="result", event="Kobe", direction="YX", part="1", length_s="6", start_s="2", bars="new")
    plan = dict(start_s=2., scale=1.)
    pair = [dict(event="Kobe", component=c, source_sha256=tab.register_rows()["Kobe", c]["matched_sha256"]) for c in "BA"]
    identity = dict(job=dict(model_sha256="model", plan=plan))
    (case / "Completed.json").write_text(json.dumps(dict(event="Kobe", orientation="YX", model_sha256="model")))
    monkeypatch.setattr(size_results, "case_folder", lambda outputs, name: case)
    monkeypatch.setattr(run_queue, "_selection", lambda root, r: (case, identity, "latest"))
    raw = json.dumps(dict(plan=plan, records=pair)).encode()
    (case / "Inputs.json").write_bytes(raw)
    identity["inputs_sha256"] = sha256(raw).hexdigest()
    assert tab._verified_folder(tmp_path, row) == case
    for wrong in (dict(bars="earlier"), dict(start_s="2.5"), dict(direction="XY")):
        assert tab._verified_folder(tmp_path, dict(row, **wrong)) is None
    raw = json.dumps(dict(plan=plan, records=pair[::-1])).encode()
    (case / "Inputs.json").write_bytes(raw)
    identity["inputs_sha256"] = sha256(raw).hexdigest()
    assert tab._verified_folder(tmp_path, row) is None


@pytest.mark.parametrize("name", [tab.EARTHQUAKE, tab.TOP, tab.BASE, "Peak floor displacement"])
def test_a_curve_has_a_legend_and_names_on_its_axes(tmp_path, name):
    figure = tab.figure(name, result_book.load_run(_case(tmp_path)))
    assert figure.axes and all(ax.get_legend() and ax.get_xlabel() and ax.get_ylabel() for ax in figure.axes)


def test_layouts_are_compared_within_one_earthquake():
    figure = tab.figure("M0 to M6: storey drift", dict(plan=dict(event="Northridge", orientation="XY")))
    assert len(figure.axes) == 2 and len(figure.axes[0].get_legend().get_texts()) == 8                  # seven layouts and the limit
    assert tab.figure("M0 to M6: storey drift", dict(plan=dict(event="Nowhere", orientation="XY"))) is None


def test_profiles_are_one_part_with_bars_and_both_axes(tmp_path, monkeypatch):
    name = "M0 to M6: storey shear"
    plan = dict(event="Northridge", orientation="YX", peak_part=1, start_s=2.52, duration_s=6.5)
    figure = tab.figure(name, dict(plan=plan))
    lines = figure.axes[0].lines
    assert [line.get_label() for line in lines] == [f"M{k} {'Earlier' if k < 5 else 'Line bars'}" for k in range(7)]
    assert lines[0].get_xdata()[0] == pytest.approx(61.69758563)
    for field, wrong in (("peak_part", 2), ("start_s", 2.5), ("duration_s", 7.5)):
        assert tab.figure(name, dict(plan=dict(plan, **{field: wrong}))) is None
    for page in tab.RUNS.glob("*_Northridge_YX"):
        copy = tmp_path / page.name
        copy.mkdir()
        for filename in ("Values.json", "Storeys.csv"):
            shutil.copyfile(page / filename, copy / filename)
    monkeypatch.setattr(tab, "RUNS", tmp_path)
    storeys = next(tmp_path.glob("*/Storeys.csv"))
    storeys.write_text(storeys.read_text(encoding="utf-8-sig").replace("total_VY_kN", "missing"))
    assert tab.figure(name, dict(plan=plan)) is None


@pytest.mark.skipif(os.environ.get("NO_TK") == "1", reason="no screen")
def test_the_tab_draws_the_marked_run(tmp_path, monkeypatch):
    row = dict(run="M0 Kobe XY", layout="M0", event="Kobe", direction="XY", part="1", bars="new", highest_use=".5", top_X_mm="1", top_Y_mm="2")
    other = dict(row, run="M1 Kobe YX", layout="M1", direction="YX", bars="earlier")
    monkeypatch.setattr(size_results, "read", lambda place: dict(Response=[other, row], Checks=[]))
    case = _case(tmp_path)
    monkeypatch.setattr(tab, "_verified_folder", lambda outputs, selected: case if selected == row else None)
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
        for ax in made.canvas.figure.axes:
            assert ax.get_legend().get_window_extent().width <= ax.get_window_extent().width
        ticket, finished = made.ticket, Future()
        finished.set_result(made.held[1])
        made.filters.choose(Bars="earlier", Layout="M0")
        root.update()
        made._wait(finished, ticket, row["run"])
        assert not made.chosen() and made.canvas is None and made.drawn is None and not made.values.get_children()
        made.filters.choose(Layout="M1")
        root.update()
        assert made.chosen() == other["run"] and made.canvas is None and not made.values.get_children()
    finally:
        root.destroy()
