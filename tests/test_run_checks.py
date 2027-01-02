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
        ([second, first, dict(first, run="repeat")], "—"),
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
    for extra in (check, dict(check, use="0.9")):
        assert not run_checks._references(dict(data, Checks=[extra, check]), tmp_path)
    assert not run_checks._references(dict(data, Checks=[dict(check, layout="M4")]), tmp_path)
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
    assert all(words in text for words in ("axial force and bending", "where a beam crosses a column", "0.47", "0.41", "1 plate reference"))
    assert "begins to yield" not in text and "no failure" not in text
    assert run_checks.explain("All members", shown) == ""


def test_filtered_evidence_cannot_clear_a_missing_or_failed_strain(place):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    try:
        root.withdraw()
        tab = run_checks.RunChecks(ttk.Notebook(root), place, "Interaction and joints")
        tab.open()
        plate = dict(tab.rows[0], key="plate_use", Result="Review >1", reference=True, use=1.2)
        tab.rows += [plate, dict(plate, reference=False, key="plate_strain", Result="FAIL", use=1.03)]
        tab.fill()
        assert "1.03" in tab.words.cget("text") and "FAIL" in tab.words.cget("text")
        tab.filters.choose(Result="Review >1")
        words = tab.words.cget("text")
        assert "1 plate reference" in words and "no strain" in words.lower()
        assert "passes" not in words.lower() and "1.03" not in words
        tab.filters.clear()
        tab.filters.choose(Layout="M1")
        assert "1 plate reference" not in tab.words.cget("text")
    finally:
        root.destroy()


def test_every_comparison_names_the_check_that_decides():
    """A ratio above 1 against a design strength without confinement looked like a failed member. The check with the real strength stands beside it."""
    index = dict(axial_use=0.79, column_core=0.18, wall_shear_pier=0.68, wall_shear_storey=1.2, plate_strain=0.4)
    assert run_checks.decided("column_axial", index) == (0.79, "axial_use")
    assert run_checks.decided_text(run_checks.decided("column_axial", index)) == "PASS 0.79 · Axial force"
    assert run_checks.decided_text(run_checks.decided("wall_shear", index)) == "FAIL 1.20 · Shear of all walls of one direction"
    assert run_checks.decided("plate_use", index) is None and run_checks.decided_text(None) == "Not checked"   # its shear check is missing
    assert run_checks.decided("unknown", index) is None
    from components.validation import check_sources
    used = {k for keys in check_sources.DECIDED_BY.values() for k in keys}
    assert used <= set(size_results.PLAIN) and not used & set(check_sources.DECIDED_BY)
    data = size_results.read(size_results.FOLDER)
    refs = run_checks._references(data, size_results.FOLDER.parent / "Runs")
    above = [r for r in refs if r["use"] > 1]
    assert above and all(r["Decided by"][:4] in ("PASS", "FAIL") for r in above)
    assert all(r["Decided by"] == "this check" for r in run_checks.rows(data))
    for row in run_checks.reference_summary(refs):
        same = [r["decided"][0] for r in refs if r["key"] == row["key"] and r["Bars"] == row["bars"] and r["decided"]]
        assert (row["decided_use"] == max(same)) if same else row["decided_use"] is None


def test_reference_summary_separates_bar_sets_and_unrounded_ratios():
    common = dict(key="brace_tension", Member="Braces", Check="Tension", Layout="M5",
                  Earthquake="Kobe", Direction="XY", Part="2", Storey="13", Element="B1")
    data = [dict(common, run="a", Bars="earlier", use=1.0),
            dict(common, run="b", Bars="latest", use=1.0000003),
            dict(common, run="c", Bars="latest", use=-1)]
    peaks = {r["bars"]: r for r in run_checks.reference_summary(data)}
    assert peaks["earlier"]["above"] == 0
    assert peaks["latest"]["above"] == peaks["latest"]["valid"] == peaks["latest"]["gaps"] == 1
    assert peaks["latest"]["use"] == 1.0000003
    assert "part 2" in peaks["latest"]["location"]


def test_report_groups_references_and_holds_an_incomplete_family_open(tmp_path, monkeypatch):
    from pathlib import Path
    from docx import Document
    from openpyxl import load_workbook

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"))
    import size_report

    data = size_results.read(size_results.FOLDER)
    check = next(c for c in data["Checks"] if c["check"] == "damper_stroke")
    data["Checks"].remove(check)
    row = next(r for r in size_report.by_method(data) if r["member"] == "Dampers")
    assert row["NLTHA"] is None and row["status"] == "Not checked"
    assert next(r for r in size_report.tables(data)["Sizes"].rows if r["member"] == "Dampers")["decision"] == "Review"
    excel, word = size_report.office(size_results.FOLDER, tmp_path)
    wb = load_workbook(excel, read_only=True)
    try:
        rows = list(wb["Review by bars"].iter_rows(min_row=5, values_only=True))
        details = list(wb["References"].iter_rows(min_row=5, values_only=True))
        assert {r[0] for r in rows} == {"earlier", "latest"}
        assert sum(r[3] + r[5] for r in rows) == len(details)
        assert sum(r[4] for r in rows) == sum(r[8] == "Review >1" for r in details)
        plate = max((r for r in rows if r[0] == "latest" and r[1] == "Steel plates"), key=lambda r: r[6])
        assert plate[6] > 1 and plate[10] < 1 and "plate" in plate[11]         # the strain or the shear of the plate decides
    finally:
        wb.close()
    words = " ".join(c.text for t in Document(word).tables for row in t.rows for c in row.cells)
    assert plate[7] in words and run_checks.reference_text(plate[6]) in words
