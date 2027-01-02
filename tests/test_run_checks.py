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


@pytest.fixture(scope="module")
def checks_root():
    if os.environ.get("NO_TK") == "1":
        pytest.skip("No Tk display")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    try:
        root.withdraw()
        yield root
    finally:
        root.destroy()


def test_the_tab_filters_and_opens_the_chosen_run(place, checks_root):
    opened, book = [], ttk.Notebook(checks_root)
    try:
        tab = run_checks.RunChecks(book, place, "Interaction and joints")
        tab.opener = opened.append
        tab.open()
        cells = lambda: [(tab.grid.set(k, "Layout"), tab.grid.set(k, "Member")) for k in tab.grid.get_children()]
        assert cells() == [("M2", "Joints"), ("M1", "Columns")]
        tab.filters.choose(Bars="earlier")
        assert cells() == [("M1", "Columns")]
        assert tab.grid.set("0", "Bars") == "Earlier"
        tab.filters.clear()
        response = place / size_results.QUEUE / "Results" / "Response.csv"
        changed = response.stat().st_mtime + 2
        response.write_bytes(response.read_bytes().replace(b"earlier", b"new"))
        os.utime(response, (changed, changed))
        tab.open()
        assert tab.grid.set("1", "Bars") == "Line bars"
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
        book.destroy()


def test_deciding_checks_stand_before_comparisons_and_the_words_explain_them():
    rows = run_checks.rows(dict(Checks=[_check("M2 Kobe XY", "plate_strain", ".41", "Steel plates", "1"), _check("M2 Kobe XY", "joint_shear", ".47", "Joints", "13")]))
    plate = dict(rows[0], reference=True, key="plate_use", use=1.2, Result="Review >1")
    shown = run_checks.group([plate, *rows], "Interaction and joints")
    assert [r["key"] for r in shown] == ["joint_shear", "plate_strain", "plate_use"]
    text = run_checks.explain("Interaction and joints", shown)
    assert all(words in text for words in ("axial force and bending", "where a beam crosses a column", "0.47", "0.41", "1 plate reference"))
    assert "begins to yield" not in text and "no failure" not in text
    assert run_checks.explain("All members", shown) == ""


def test_filtered_evidence_cannot_clear_a_missing_or_failed_strain(place, checks_root):
    book = ttk.Notebook(checks_root)
    try:
        tab = run_checks.RunChecks(book, place, "Interaction and joints")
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
        book.destroy()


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
        paths = list(wb["Strength paths"].iter_rows(min_row=5, values_only=True))
        assert {row[0] for row in paths} == {"Matched pages", "All saved"}
        for key, basis in (("axial_use", "Gross axial limit"), ("both_axes_use", "Confined core"), ("column_core", "Corner bar"), ("beam_core", "Corner bar"), ("wall_core","End and web")):
            path, = (row for row in paths if row[-1] == key and row[0] == "All saved")
            assert path[3] == basis
            assert path[4] == max(float(x["use"]) for x in data["Checks"] if x["check"] == key)
        replay = list(wb["Column replay"].iter_rows(min_row=5, values_only=True))
        assert len(replay) == 3 * len(list(run_checks.column_evidence(data)))
        assert all(x[13] / x[14] == pytest.approx(x[15]) and x[13] / x[16] == pytest.approx(x[17]) for x in replay)
        matched = list(wb["Saved review"].iter_rows(min_row=5, values_only=True))
        assert len(matched) == sum(r[4] for r in rows)
        assert sum(x[10] != "No match" for x in matched) == len(run_checks._verified("Reviewed.csv"))
        assert sum(x[10] == "Transfer >1" and x[14] > 1 for x in matched) >= 31
        intervals = list(wb["Interval review"].iter_rows(min_row=5, values_only=True))
        assert len(intervals) == len(data["Response"])
        assert sum("cover 1." in x[5] for x in intervals) == 3
        count = sum(x[6] is not None for x in intervals)
        assert count >= 32
        repeated = list(wb["Repeated locations"].iter_rows(min_row=5, values_only=True))
        assert len(repeated) == len(set(x[:3] for x in repeated)) >= 185
        assert all(x[3] == x[5] + x[7] and x[4] == x[6] + x[8] == count for x in repeated)
        assert sum(x[0] == "Transfer / Vn" and x[3] >= 31 for x in repeated) >= 50
        assert {x[1] for x in repeated if x[0] == "Net RC" and x[3] >= 26} >= {
            "X6_Z20-22.5_X10-14", "X6_Z24-26.5_X10-14"}
        hector = {x[0]: x for x in intervals if x[1:4] == ("Hector Mine", "YX", 1)}
        for key, expected in (("M0", 1.39395), ("M1", 1.32281), ("M2", 1.38589)):
            assert hector[key][6:8] == ("X12_Z12-14.5_X16-18", 4)
            assert hector[key][8] == pytest.approx(expected, abs=5e-6)
        later, = (x for x in intervals if x[:4] == ("M0", "Hector Mine", "YX", 2))
        assert later[8] == pytest.approx(.66847, abs=5e-6)
        assert later[-1] == 0
        options = list(wb["Fixed actions"].iter_rows(min_row=5, values_only=True))
        assert options[0][3] == pytest.approx(1.2664367)
        assert options[2][5] == count * 225
        assert options[-1][4] >= 39 and options[-1][5] == count * 100
        if count == 32:
            assert options[2][4] == 0 and options[-1][4] == 39
    finally:
        wb.close()
    words = " ".join(c.text for t in Document(word).tables for row in t.rows for c in row.cells)
    assert plate[7] in words and run_checks.reference_text(plate[6]) in words
    if count == 32:
        assert "740/7200" in words and "2308/3200" in words
        assert "31 of 32 matched intervals at 50 coupling beam locations" in " ".join(
            p.text for p in Document(word).paragraphs)
    assert "1.39395" in words and "1.32281" in words and "cover 1.06897" in words


def test_repeat_location_rejects_duplicate_instead_of_inflating_counts(monkeypatch):
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"))
    import size_report
    row = dict(run="M1", beam="456", storey="19")
    with pytest.raises(ValueError, match="Duplicate"):
        size_report._repeat_locations([], [row, row])


def test_distinct_axial_peaks_and_strength_paths(monkeypatch):
    data = size_results.read(size_results.FOLDER)
    run = "OutriggerBeamsT3_M5_Northridge_YX_ULS_1"
    row, = (r for r in run_checks.column_evidence(data) if r["run"] == run)
    assert row["sample_column"] == row["fine_column"] == "1009"
    assert row["reference_column"] == "1010"
    assert float(row["fine_axial_use"]) > float(row["sample_axial_use"])
    for k in ("sample", "fine", "reference"):
        area = float(row[k + "_As_mm2"])
        cap = .8 * (.85 * 36 * (1300**2 - area) + 550 * area) / 1000
        assert float(row[k + "_cap_kN"]) == pytest.approx(cap)
        assert float(row[k + "_fcc_MPa"]) > 36
    for bad in ([row, row], [dict(row, bars="wrong")], [dict(row, core="Concrete01")],
                [dict(row, fine_record_s="-1")], [dict(row, published_axial_use="0")]):
        monkeypatch.setattr(run_checks, "_verified", lambda name: bad)
        assert not list(run_checks.column_evidence(data))


def test_saved_review_cannot_reuse_a_different_record_or_duplicate():
    saved, *_ = run_checks._verified("Reviewed.csv")
    row = dict(saved, use=float(saved["use"]), length=10.0, reference=True)
    assert run_checks._attach([row], [saved])[0]["Finding"] == "Within screen"
    for key in ("archive", "model", "page", "Bars", "Element", "Storey", "key", "use", "ratio", "time_s"):
        run_checks._attach([row], [dict(saved, **{key: "nan"})])
        assert row["Finding"] == "No match" and "review" not in row
    run_checks._attach([row], [saved, saved])
    assert row["Finding"] == "No match" and "review" not in row


def test_saved_pier_and_coupling_evidence_has_one_row_per_location(tmp_path):
    from collections import Counter
    import shutil
    at = run_checks.EVIDENCE
    for file in ("Manifest.json", "Reviewed.csv"):
        shutil.copyfile(at / file, tmp_path / file)
    rows = run_checks._verified("Reviewed.csv", tmp_path)
    assert len(rows) >= 210
    with (tmp_path / "Reviewed.csv").open("ab") as f:
        f.write(b"extra")
    assert not run_checks._verified("Reviewed.csv", tmp_path)
    data = size_results.read(size_results.FOLDER)
    flags = run_checks.group(run_checks._references(data, size_results.FOLDER.parent / "Runs"), run_checks.REVIEW)
    reviewed = [r for r in flags if "review" in r]
    assert len(reviewed) == len(rows)
    cohort = [r for r in reviewed if "Hector-Mine" not in r["run"] or r["run"] in {
        "OutriggerBeamsT3_M0_Hector-Mine_YX_ULS_1", "OutriggerBeamsT3_M1_Hector-Mine_YX_ULS_1",
        "OutriggerBeamsT3_M2_Hector-Mine_YX_ULS_1", "OutriggerBeamsT3_M0_Hector-Mine_YX_ULS_2"}]
    cohort = [r for r in cohort if any(x in r["run"] for x in ("_Chi-Chi_", "_Northridge_", "_Hector-Mine_"))]
    assert Counter(r["Finding"] for r in cohort) == {"Within screen": 95, "RC >1": 70, "Transfer >1": 31, "N-M-V >1": 14}
    assert all(r["use"] > 1 and r["Result"] == "Review >1" for r in reviewed)
    piers = run_checks._members(cohort, "Piers.csv", "pier", 225)
    beams = run_checks._members(cohort, "Coupling.csv", "beam", 100)
    assert len({(r["run"], r["pier"]) for r in piers}) == len(piers) == 7200
    assert len({(r["run"], r["beam"]) for r in beams}) == len(beams) == 3200
    assert sum(float(p["plate_ratio"]) > 1 for p in piers) == 22
    assert sum(float(p["rc_ratio"]) > 1 for p in piers) == 740
    assert all(float(p["rc_ratio"]) == pytest.approx(float(p["rc_shear_kN"]) / float(p["rc_limit_kN"])) for p in piers)
    assert sum(float(b["ratio"]) > 1 for b in beams) == 2308
    assert all(float(b["ratio"]) == pytest.approx(float(b["demand_kN"]) / float(b["nominal_kN"])) for b in beams)


def test_incremental_evidence_only_reuses_complete_matching_sets(monkeypatch, tmp_path):
    from pathlib import Path
    from collections import defaultdict
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"))
    import saved_evidence as se
    data = size_results.read(size_results.FOLDER)
    above = defaultdict(list)
    for ref in run_checks._references(data, size_results.FOLDER.parent / "Runs"):
        if ref["use"] > 1:
            above[ref["run"]].append(ref)
    at = run_checks.EVIDENCE
    saved, piers, beams, provenance, columns = se._reuse(at, data, above)
    assert len(piers) == 225 * len(provenance) and len(beams) == 100 * len(provenance)
    assert len(saved) == sum(len(above[name]) for name in provenance)
    assert set(columns) >= set(provenance)
    with pytest.raises(ValueError):
        se._reuse(tmp_path, data, above)
    first = next(iter(provenance))
    above[first][0]["archive"] = "different"
    with pytest.raises(ValueError, match="prior"):
        se._reuse(at, data, above)
    del above[first]
    with pytest.raises(ValueError, match="prior"):
        se._reuse(at, data, above)


def test_fixed_thickness_inverts_the_saved_plate_expression(monkeypatch):
    import numpy as np
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"))
    import saved_evidence as se
    actions = np.zeros((2, 4, 24))
    actions[:, :, 6:9] = np.array([[300, 400, 0], [0, 0, 720], [0, 2400, 0], [1800, 8000, 2150]])
    actions[1] *= -1
    use, thickness = se._plate_fields(actions, np.array([2000.] * 4), np.array([55.] * 4))
    assert np.allclose(use[0], use[1])
    assert np.allclose(thickness[0], thickness[1])
    check, _ = se._plate_fields(actions, np.array([2000.] * 4), thickness[0] * 1.000001)
    assert np.all(check <= 1) and np.allclose(check, 1, atol=1e-5)


def test_saved_review_button_shows_the_matched_object_and_resets_filters(tmp_path, checks_root):
    book = ttk.Notebook(checks_root)
    try:
        tab = run_checks.RunChecks(book, tmp_path, "Interaction and joints")
        tab.open()
        tab.filters.choose(Layout="M0")
        tab._review()
        assert len(tab.drawn) >= 210
        findings = [r["Finding"] for r in tab.drawn]
        assert "Decided by" in tab.grid["displaycolumns"]
        tab.filters.choose(Finding="Transfer >1")
        assert len(tab.drawn) == findings.count("Transfer >1") >= 31 and "Review 58" in tab.source.cget("text")
        assert "Transfer" in tab.grid.cget("displaycolumns")
        tab.filters.choose(Finding="RC >1")
        assert len(tab.drawn) == findings.count("RC >1") >= 70
        tab.show.set(run_checks.STRENGTH)
        tab.filters.clear()
        assert "Basis" in tab.grid["displaycolumns"] and "36 MPa" in tab.words.cget("text")
        assert {r["key"] for r in tab.drawn} == set(run_checks.PATHS)
        assert all(not r.get("reference") for r in tab.drawn)
        pos = next(i for i,r in enumerate(tab.drawn) if r["key"] == "axial_use")
        tab.grid.selection_set(str(pos))
        tab.describe()
        assert "0.85 × 36" in tab.source.cget("text")
        tab.show.set("All members")
        tab.fill()
        assert not any(r.get("reference") for r in tab.drawn)
    finally:
        book.destroy()


def test_a_marked_plate_or_coupling_comparison_shows_the_value_of_the_whole_section(tmp_path, checks_root):
    book = ttk.Notebook(checks_root)
    try:
        tab = run_checks.RunChecks(book, tmp_path, "Published references")
        tab.open()
        for key, words in (("plate_use", "345 MPa"), ("coupling_shear", "only tensile N")):
            at = next(i for i, r in enumerate(tab.drawn) if r["key"] == key)
            tab.grid.selection_set(str(at))
            tab.describe()
            assert words in tab.source.cget("text")
    finally:
        book.destroy()
