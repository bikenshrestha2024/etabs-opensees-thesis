"""Every check of all finished runs in one table with filters. [REF docs/source/components/ui/run_checks.py.md]"""
import csv
import json
import os
import tkinter as tk
from tkinter import ttk

import pytest

from components.ui import run_checks, size_results

FIELDS = "run", "layout", "event", "direction", "part", "member", "compared", "check", "use", "storey", "place"


def _check(run, check, use, member="Columns", storey="2", place="60"):
    layout, event, direction = run.split()
    return dict(zip(FIELDS, (run, layout, event, direction, "1", member, "Shear", check, use, storey, place)))


CHECKS = [_check("M1 Kobe YX", "column_core", ".2"), _check("M1 Kobe YX", "both_axes_use", ".6"), _check("M2 Chi-Chi XY", "joint_shear", "1.02", "Joints", "13"),
          _check("M2 Chi-Chi XY", "damper_force", ".75", "Dampers", "13"), _check("M2 Chi-Chi XY", "damper_stroke", ".3", "Dampers", "13")]


def test_the_highest_ratio_comes_first_and_every_row_has_its_clause():
    rows = run_checks.rows(dict(Checks=CHECKS))
    assert all(r["Bars"] == "—" for r in rows)
    assert [r["D/C"] for r in rows] == ["1.02", "0.75", "0.60", "0.30", "0.20"]
    assert rows[0]["Result"] == "FAIL" and rows[1]["Result"] == "PASS"
    assert rows[0]["Layout"] == "M2" and rows[0]["Earthquake"] == "Chi-Chi" and rows[0]["Direction"] == "XY" and rows[0]["Storey"] == "13"
    assert "Annex A §4.4.1" in rows[0]["Code or source"]


def test_only_a_unique_matching_response_identifies_the_bars():
    first = dict(CHECKS[0], bars="earlier")
    second = dict(CHECKS[2], bars="new")
    for responses, expected in (
        ([second, first], "earlier"),
        ([second], "—"),
        ([second, first, first], "—"),
        ([second, first, dict(first, bars="new")], "—"),
        ([second, dict(first, part="2")], "—"),
        ([second, dict(first, bars="")], "—"),
    ):
        shown = run_checks.rows(dict(Checks=CHECKS, Response=responses))
        assert len(shown) == len(CHECKS)
        assert all(r["Bars"] == (expected if r["Layout"] == "M1" else "latest") for r in shown)


def test_interaction_and_joints_are_one_group_and_dampers_another():
    rows = run_checks.rows(dict(Checks=CHECKS))
    assert [r["key"] for r in run_checks.group(rows, "Interaction and joints")] == ["joint_shear", "both_axes_use"]
    assert [r["key"] for r in run_checks.group(rows, "Dampers")] == ["damper_force", "damper_stroke"]
    assert run_checks.group(rows, "All members") == rows


@pytest.mark.parametrize("bad", ["nan", "inf", "", "-0.1"])
def test_unusable_ratio_is_open(bad):
    assert run_checks.rows(dict(Checks=[dict(CHECKS[0], use=bad)]))[0]["Result"] == "Open"


def test_reference_is_matched_to_the_interval_and_shown_once(tmp_path):
    run = "OutriggerBeamsT3_M1_Kobe_YX_ULS_1"
    check = dict(CHECKS[0], run=run)
    info = dict(layout="M1", event="Kobe", direction="YX", part=1, start_s=2, length_s=4, full_record=False)
    response = dict(info, run=run, bars="new")
    data = dict(Response=[response], Checks=[check])
    folder = tmp_path / "one"
    folder.mkdir()
    path = folder / "Values.json"
    path.write_text(json.dumps(info))
    text = ("check,counts,member_kind,title,use,storey,member,basis\n"
            "column_core,decides,Columns,Core,0.200004,2,60,Strain\n"
            "plate_use,side value,Plates,Interaction,1.00001,1,P1,Reference\n"
            "brace_compression,side value,Braces,Compression,1.1,13,B1,Reference\n")
    table = folder / "Checks.csv"
    table.write_text(text)
    refs = run_checks._references(data, tmp_path)
    assert [r["key"] for r in refs] == ["brace_compression", "plate_use"]
    assert all(r["Bars"] == "latest" for r in refs)
    assert not run_checks._references(dict(Checks=[check]), tmp_path)
    assert not run_checks._references(dict(data, Response=[response, response]), tmp_path)
    unknown = run_checks._references(dict(data, Response=[dict(response, bars=None)]), tmp_path)
    assert [r["Bars"] for r in unknown] == ["—", "—"]
    assert all(r["Result"] == "Review >1" for r in refs)
    assert run_checks.group(refs, "Published references") == refs
    assert run_checks.group(refs, "Interaction and joints") == refs[1:]
    assert not run_checks.group(refs, "All members")
    for bad in (text.replace("0.200004", "0.20002"), text + text.splitlines()[-1]):
        table.write_text(bad)
        assert not run_checks._references(data, tmp_path)
    table.write_text(text)
    for key, value in (("start_s", 0), ("part", 2), ("direction", "XY"), ("full_record", True)):
        path.write_text(json.dumps(dict(info, **{key: value})))
        assert not run_checks._references(data, tmp_path)
    path.write_text(json.dumps(info))
    (tmp_path / "two").mkdir()
    (tmp_path / "two" / "Values.json").write_text(json.dumps(info))
    assert not run_checks._references(data, tmp_path)


@pytest.fixture
def place(tmp_path, monkeypatch):
    folder = tmp_path / size_results.QUEUE / "Results"
    folder.mkdir(parents=True)
    responses = [dict(CHECKS[0], bars="earlier"), dict(CHECKS[2], bars="new")]
    for name, data in (("Checks", CHECKS), ("Response", responses), ("Sizes", []), ("Linear", [])):
        with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, list(data[0]) if data else ["run"])
            writer.writeheader()
            writer.writerows(data)
    monkeypatch.setattr(size_results, "folder", lambda outputs: folder)
    return tmp_path


def test_the_tab_filters_and_opens_the_chosen_run(place):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    try:
        root.withdraw()
        opened, book = [], ttk.Notebook(root)
        tab = run_checks.RunChecks(book, place, "Interaction and joints")
        tab.opener = opened.append
        tab.open()
        cells = lambda: [(tab.grid.set(k, "Layout"), tab.grid.set(k, "Member")) for k in tab.grid.get_children()]
        assert cells() == [("M2", "Joints"), ("M1", "Columns")]
        tab.filters.choose(Bars="earlier")
        assert cells() == [("M1", "Columns")]
        assert tab.grid.set("0", "Bars") == "earlier"
        tab.filters.clear()
        response = place / size_results.QUEUE / "Results" / "Response.csv"
        changed = response.stat().st_mtime + 2
        response.write_bytes(response.read_bytes().replace(b"earlier", b"new"))
        os.utime(response, (changed, changed))
        tab.open()
        assert tab.grid.set("1", "Bars") == "latest"
        tab.filters.choose(Earthquake="Kobe")
        assert cells() == [("M1", "Columns")]
        assert "1 of 2" in tab.count.cget("text")
        tab.grid.selection_set(tab.grid.get_children()[0])
        tab.describe()
        assert "NBC 105:2025" in tab.source.cget("text")
        assert tab.chosen() == "M1 Kobe YX"
        tab.checks()
        assert opened == ["M1 Kobe YX"]
        tab.filters.clear()
        tab.show.set("All members")
        tab.fill()
        assert len(cells()) == 5
    finally:
        root.destroy()


def test_deciding_checks_stand_before_comparisons_and_the_words_explain_them():
    rows = run_checks.rows(dict(Checks=[_check("M2 Kobe XY", "plate_strain", ".41", "Steel plates", "1"), _check("M2 Kobe XY", "joint_shear", ".47", "Joints", "13")]))
    plate = dict(rows[0], reference=True, key="plate_use", use=1.2, Result="Review >1")
    shown = run_checks.group([plate, *rows], "Interaction and joints")
    assert [r["key"] for r in shown] == ["joint_shear", "plate_strain", "plate_use"]
    text = run_checks.explain("Interaction and joints", shown)
    assert all(words in text for words in ("axial force and bending at the same time", "where a beam crosses a column", "highest 0.47", "no failure", "begins to yield", "highest 0.41 of its limit", "1 yellow row"))
    assert run_checks.explain("All members", shown) == ""
