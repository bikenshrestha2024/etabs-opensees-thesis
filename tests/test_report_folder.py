"""One folder holds every Excel, Word, PDF and table report. [REF docs/source/tests/test_report_folder.py.md]"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import zipfile

import pytest

from components.validation import report_folder as folder

ROOT = Path(__file__).resolve().parents[1]
RUN = "M1_Kobe_XY_ULS_1_1"


def _write(path, data=b"x", age=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if age:
        when = path.stat().st_mtime - age
        os.utime(path, (when, when))
    return path


@pytest.fixture
def cases(tmp_path):
    """M1 with one report of every stage, M2 with a short trial, and the reviews beside them."""
    base = tmp_path / "Study"
    m1 = base / "M1"
    gravity = m1 / "02_GRAVITY/RUNS/OpenSees_Complete_Gravity_Model/SOLVER_DIRECT_OPENSEES/PHYSICAL_32/GRAVITY_1.0D_1.0L"
    _write(gravity / "20261223_01/Gravity_GRAVITY_1.0D_1.0L_Load_Path_Summary.csv", b"old", 900)
    _write(gravity / "20261223_02/Gravity_GRAVITY_1.0D_1.0L_Load_Path_Summary.csv", b"new")
    _write(gravity / "20261223_02/Gravity_Result_V110.json", b"raw state")
    _write(m1 / "03_ESM/RUNS/LINEAR_FOUNDATION_ULS/ESM_ULS_E_X/20261223T1/02_RESULTS/ESM_ULS_E_X.csv")
    _write(m1 / "04_MODAL/RUNS/ULS/20261223T1/03_EXCEL/NBC105_Modal_V111.xlsx", b"old", 900)
    _write(m1 / "04_MODAL/RUNS/ULS/20261223T2/03_EXCEL/NBC105_Modal_V111.xlsx", b"newest")
    _write(m1 / "04_MODAL/RUNS/SLS/20261223T2/04_FIGURES/NBC105_Modal_V111.pdf")
    _write(m1 / "05_MRSM/RUNS/ULS/20261223T2/03_EXCEL/MRSM_Results_V134.xlsx")
    _write(m1 / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261223_2/Beam_Design.csv")
    _write(m1 / "09_SOFTWARE_DIAGNOSTICS/CODE_CHECK/20261223_2/Code_Check.csv")
    _write(m1 / "OpenSees_ID_and_Support_Audit.xlsx")
    _write(m1 / "OpenSees_Complete_Model_Data_V118.json", b"private model")
    run = m1 / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / RUN
    _write(run / "Inputs.json", json.dumps({"plan": {}}).encode())
    _write(run / "Completed.json", b"{}")
    _write(run / "RUN_REPORT/Run_Report.docx", b"first", 900)
    _write(run / "RUN_REPORT_2/Run_Report.docx", b"second")
    _write(run / "RUN_REPORT_2/figures/07_Base_Shear_Roof.png")
    _write(run / "RESULT_BOOK/Result_Book.pdf")
    _write(run / "NONLINEAR_RC/XY/Wall_Pier_Checks.csv")
    _write(run / "NONLINEAR_RC/XY/Building_Nonlinear_history.csv", b"raw history")
    trial = base / "M2/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/M2_Kobe_XY_ULS_2_2"
    _write(trial / "Inputs.json", json.dumps({"plan": {"duration_s": 5., "beam_axial": 1e-5}}).encode())
    _write(trial / "Completed.json", b"{}")
    _write(trial / "RUN_REPORT/Run_Report.xlsx")
    _write(base / "Layout_Comparison_XY/Layout_Comparison.csv")
    _write(base / "Layout_Comparison_XY/Result_Book.pdf")
    _write(base / "Linear_review/20261223_1/Review.html", b"old", 900)
    _write(base / "Linear_review/20261223_2/Review.html", b"new review")
    _write(base / "Linear_review/20261223_2/M0-M6.xlsx")
    _write(base / "Sizing_schedule/20261224_1/Sizing_Schedule.xlsx")
    _write(base / "Stiffness_Basis/Stiffness_Basis.xlsx")
    _write(base / "M1/09_SOFTWARE_DIAGNOSTICS/COMBINATION_CHECK/20261224_1/Storey_Use.csv")
    stiffness = m1 / "09_SOFTWARE_DIAGNOSTICS/RUNS/PRELOADED/STOREY_STIFFNESS"
    _write(stiffness / "20261225T1/02_RESULTS/Stiffness_Basis.xlsx", b"old", 900)
    _write(stiffness / "20261225T2/02_RESULTS/Stiffness_Basis.xlsx", b"new stiffness")
    _write(stiffness / "20261225T2/02_RESULTS/irregularity_review/NBC105_Irregularity_Response_V134.csv", b"detail")
    _write(base / "Notes/private.docx", b"not a report of this program")
    return base


def _files(root):
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_one_report_is_added_to_the_list_without_touching_the_other_lines(tmp_path):
    """A program that adds one file must not rewrite the lines of other people."""
    root = tmp_path / "REPORTS"
    _write(root / "a" / "one.xlsx", b"first")
    head = b"\xef\xbb\xbf" + ",".join(folder.COLUMNS).encode() + b"\r\nM0,x,old,,b/other.csv,2026-01-01 00:00:00,1.0,public copy,00,\n"
    (root / folder.INDEX).write_bytes(head)
    card = dict(layout="M0\u2013M6", stage="Earthquake set", report="Excel workbook", basis="Research review")
    folder.add_file(root, "a/one.xlsx", **card)
    assert (root / folder.INDEX).read_bytes().startswith(head)
    row = folder.index_rows(root)["a/one.xlsx"]
    assert (row["layout"], row["state"], row["sha256"]) == ("M0\u2013M6", "public copy", hashlib.sha256(b"first").hexdigest())
    _write(root / "a" / "one.xlsx", b"second")
    folder.add_file(root, "a/one.xlsx", **card)
    text = (root / folder.INDEX).read_bytes()
    assert text.startswith(head) and text.count(b"one.xlsx") == 1 and folder.index_rows(root)["a/one.xlsx"]["sha256"] == hashlib.sha256(b"second").hexdigest()


def test_every_report_is_collected_in_one_folder(cases):
    before = {p: p.read_bytes() for p in cases.rglob("*") if p.is_file()}
    done = folder.collect(cases / "M1")
    assert done["folder"] == cases / "REPORTS" and not done["problems"]
    assert _files(cases / "REPORTS") == {
        "INDEX.csv", "README.md",
        "M1/1_GRAVITY/GRAVITY_1.0D_1.0L/Gravity_GRAVITY_1.0D_1.0L_Load_Path_Summary.csv",
        "M1/2_STATIC/LINEAR_FOUNDATION_ULS/ESM_ULS_E_X.csv",
        "M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx", "M1/3_MODAL/SLS/NBC105_Modal_V111.pdf",
        "M1/4_SPECTRUM/ULS/MRSM_Results_V134.xlsx",
        f"M1/6_NONLINEAR/{RUN}/RUN_REPORT_2/Run_Report.docx", f"M1/6_NONLINEAR/{RUN}/RUN_REPORT_2/figures/07_Base_Shear_Roof.png",
        f"M1/6_NONLINEAR/{RUN}/RESULT_BOOK/Result_Book.pdf", f"M1/6_NONLINEAR/{RUN}/CHECK_TABLES/Wall_Pier_Checks.csv",
        "M1/7_STEEL_DESIGN/Beam_Design.csv", "M1/8_CODE_CHECK/Code_Check.csv", "M1/9_MODEL_CHECKS/OpenSees_ID_and_Support_Audit.xlsx",
        "M2/6_NONLINEAR_TRIALS/M2_Kobe_XY_ULS_2_2/RUN_REPORT/Run_Report.xlsx",
        "ALL_LAYOUTS/LAYOUT_COMPARISON/Layout_Comparison_XY/Layout_Comparison.csv", "ALL_LAYOUTS/LAYOUT_COMPARISON/Layout_Comparison_XY/Result_Book.pdf",
        "M1/8_LOAD_COMBINATIONS/Storey_Use.csv", "M1/8_STIFFNESS/Stiffness_Basis.xlsx", "ALL_LAYOUTS/SIZING_SCHEDULE/Sizing_Schedule.xlsx", "ALL_LAYOUTS/STIFFNESS/Stiffness_Basis.xlsx",
        "ALL_LAYOUTS/LINEAR_REVIEW/Review.html", "ALL_LAYOUTS/LINEAR_REVIEW/M0-M6.xlsx"}, "raw histories, model data and unknown files stay where they are"
    assert (cases / "REPORTS/M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx").read_bytes() == b"newest"
    assert (cases / "REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/Review.html").read_bytes() == b"new review"
    assert {p: p.read_bytes() for p in before} == before, "the originals are copied and never moved"


def test_the_index_names_each_file_with_its_origin_and_hash(cases):
    root = folder.collect(cases / "M1")["folder"]
    rows = {r["file"]: r for r in csv.DictReader((root / "INDEX.csv").open(encoding="utf-8-sig"))}
    assert set(rows) == _files(root) - {"INDEX.csv", "README.md"}
    word = rows[f"M1/6_NONLINEAR/{RUN}/RUN_REPORT_2/Run_Report.docx"]
    assert word["layout"] == "M1" and word["report"] == "Word report · Kobe XY ULS" and word["basis"] == "Beams held by the rigid floor"
    assert word["sha256"] == hashlib.sha256(b"second").hexdigest()
    assert word["source"] == f"M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/{RUN}/RUN_REPORT_2/Run_Report.docx"
    assert rows["M2/6_NONLINEAR_TRIALS/M2_Kobe_XY_ULS_2_2/RUN_REPORT/Run_Report.xlsx"]["basis"] == "Released beams, 5 s trial"
    text = (root / "README.md").read_text(encoding="utf-8") + (root / "INDEX.csv").read_text(encoding="utf-8-sig")
    assert "not a design approval" in text and str(cases) not in text, "the folder can be shared without private paths"


def test_a_second_collection_copies_only_what_is_new(cases):
    root = folder.collect(cases / "M1")["folder"]
    assert folder.collect(cases / "M2")["copied"] == 0
    newer = _write(cases / "M1/04_MODAL/RUNS/ULS/20261223T3/03_EXCEL/NBC105_Modal_V111.xlsx", b"third")
    os.utime(newer, (newer.stat().st_mtime + 60,) * 2)
    assert folder.collect(cases)["copied"] == 1
    assert (root / "M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx").read_bytes() == b"third"


def test_a_file_the_reader_changed_is_kept(cases):
    root = folder.collect(cases / "M1")["folder"]
    mine = root / "M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx"
    mine.write_bytes(b"with my own notes")
    os.utime(mine, (mine.stat().st_mtime + 30,) * 2)
    for _ in range(2):
        folder.collect(cases / "M1")
        assert mine.read_bytes() == b"with my own notes"
        assert (mine.parent / "NBC105_Modal_V111_2.xlsx").read_bytes() == b"newest"
        assert len(list(mine.parent.iterdir())) == 2, "one fresh copy beside the changed file is enough"
    rows = {r["file"]: r for r in csv.DictReader((root / "INDEX.csv").open(encoding="utf-8-sig"))}
    assert rows["M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx"]["state"] == "changed by the reader"


def test_a_file_that_is_open_elsewhere_is_reported(cases, monkeypatch):
    real = folder.shutil.copy2

    def copy(source, target):
        if "Modal" in str(source):
            raise PermissionError("in use")
        return real(source, target)

    monkeypatch.setattr(folder.shutil, "copy2", copy)
    done = folder.collect(cases / "M1")
    assert len(done["problems"]) == 2 and all("Close it" in p for p in done["problems"])
    assert (cases / "REPORTS/M1/8_CODE_CHECK/Code_Check.csv").is_file()


def test_a_single_case_keeps_its_reports_inside_itself(tmp_path):
    case = tmp_path / "Tower_A"
    _write(case / "04_MODAL/RUNS/ULS/20261223T1/03_EXCEL/NBC105_Modal_V111.xlsx")
    assert folder.collect(case)["folder"] == case / "REPORTS"
    assert (case / "REPORTS/Tower_A/3_MODAL/ULS/NBC105_Modal_V111.xlsx").is_file()


def test_new_reports_of_a_run_are_written_into_the_folder(cases, tmp_path):
    runs = cases / "M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
    assert folder.home(runs / RUN) == cases / "REPORTS/M1/6_NONLINEAR" / RUN
    (runs / RUN / "Completed.json").unlink()
    assert folder.home(runs / RUN) == cases / "REPORTS/M1/6_NONLINEAR_TRIALS" / RUN
    assert folder.home(tmp_path / "any_run") == tmp_path / "any_run", "a run outside a case keeps its report beside its data"


def test_a_run_with_an_elastic_building_is_not_filed_as_nonlinear(cases):
    run = cases / "M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / RUN
    (run / "Inputs.json").write_text(json.dumps({"plan": {"level": "ELASTIC_TOWER"}}))
    assert folder.home(run) == cases / "REPORTS/M1/6_ELASTIC_BUILDING" / RUN
    assert folder.run_basis(run) == "Elastic building, only the dampers are nonlinear"
    text = (folder.collect(cases)["folder"] / "README.md").read_text(encoding="utf-8")
    assert "6_ELASTIC_BUILDING" in text and "Kobe XY ULS" not in text.split("## Full nonlinear records")[1], "it must not stand in the table of nonlinear records"


def test_a_report_moves_to_the_folder_of_its_model_after_a_correction(cases):
    """A copy that an earlier version filed elsewhere goes, a file that the reader changed stays."""
    run = cases / "M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / RUN
    root = folder.collect(cases)["folder"]
    mine = root / f"M1/6_NONLINEAR/{RUN}/RESULT_BOOK/Result_Book.pdf"
    mine.write_bytes(b"with my own notes")
    (run / "Inputs.json").write_text(json.dumps({"plan": {"level": "ELASTIC_TOWER"}}))
    folder.collect(cases)
    assert _files(root / "M1/6_NONLINEAR") == {f"{RUN}/RESULT_BOOK/Result_Book.pdf"} and mine.read_bytes() == b"with my own notes"
    assert (root / f"M1/6_ELASTIC_BUILDING/{RUN}/RUN_REPORT_2/Run_Report.docx").is_file()
    assert (run / "RUN_REPORT_2/Run_Report.docx").is_file(), "the original stays"


def test_a_report_written_here_is_not_covered_by_an_older_one(cases):
    home = folder.home(cases / "M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / RUN)
    _write(home / "RUN_REPORT/Run_Report.docx", b"written here")
    folder.collect(cases / "M1")
    assert [p.name for p in home.glob("RUN_REPORT*")] == ["RUN_REPORT"]
    rows = {r["file"]: r for r in csv.DictReader((cases / "REPORTS/INDEX.csv").open(encoding="utf-8-sig"))}
    row = rows[f"M1/6_NONLINEAR/{RUN}/RUN_REPORT/Run_Report.docx"]
    assert row["report"] == "Word report · Kobe XY ULS" and row["state"] == "written here"


def test_the_command_line_collects_a_whole_study(cases, capsys):
    assert folder.main([str(cases)]) == 0
    assert f"[OUTPUT] {cases / 'REPORTS'}" in capsys.readouterr().out


def test_the_report_writers_use_the_folder(cases, monkeypatch):
    from components.nonlinear_time_history import result_book, run_report

    data = cases / "M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / RUN
    run = dict(folder=data, layout="M1", result=dict(status="COMPLETED"), members=None)
    monkeypatch.setattr(result_book, "load_run", lambda _: run)
    monkeypatch.setattr(run_report.report_tables, "build", lambda _: [])
    monkeypatch.setattr(run_report.report_tables, "missing", lambda *_: [])
    monkeypatch.setattr(run_report, "findings", lambda _: [])
    monkeypatch.setattr(run_report, "_limits", lambda _: [])
    monkeypatch.setattr(result_book, "_title", lambda _: "M1")
    monkeypatch.setattr(result_book, "FIGURES", ())
    monkeypatch.setattr(run_report.report_figures, "FIGURES", ())
    home = cases / "REPORTS/M1/6_NONLINEAR" / RUN
    assert run_report.build(data, workbook=False, word=False) == home / "RUN_REPORT"
    assert run_report.build(data, workbook=False, word=False) == home / "RUN_REPORT_2", "an earlier report stays"
    assert f"M1/6_NONLINEAR/{RUN}/RUN_REPORT/Run_Report.json" in folder.index_rows(cases / "REPORTS"), "the index is up to date after each report"
    book = home / "RESULT_BOOK_2"
    _write(book / "Result_Book.pdf")
    os.utime(book / "Result_Book.pdf", ((data / "RESULT_BOOK/Result_Book.pdf").stat().st_mtime + 60,) * 2)
    assert result_book.latest_book(data) == book, "a book in the folder is found from the run"


def test_the_place_for_a_new_comparison(cases):
    place = folder.comparison(cases / "M1")
    assert place.parent == cases / "REPORTS/ALL_LAYOUTS/LAYOUT_COMPARISON" and not place.exists()
    place.mkdir(parents=True)
    assert folder.comparison(cases / "M2") != place


def test_the_damper_sizing_has_its_own_place_and_is_listed(cases):
    place = folder.comparison(cases / "M1", folder.DAMPERS, "Dampers")
    assert place.parent == cases / "REPORTS/ALL_LAYOUTS/FVD_SIZING" and place.name.startswith("Dampers_")
    _write(place / "FVD_Sizing.docx")
    row, = [r for r in folder.write_index(cases / "REPORTS") if "FVD_SIZING" in r["file"]]
    assert (row["layout"], row["stage"]) == ("M0–M6", "Damper sizing")
    assert "FVD_SIZING" in (cases / "REPORTS/README.md").read_text(encoding="utf-8")


def test_the_common_bars_have_their_own_place_and_are_listed(cases):
    place = folder.comparison(cases / "M1", folder.BARS, "Bars")
    assert place.parent == cases / "REPORTS/ALL_LAYOUTS/COMMON_BARS"
    _write(place / "Common_Bars.xlsx")
    row, = [r for r in folder.write_index(cases / "REPORTS") if "COMMON_BARS" in r["file"]]
    assert (row["layout"], row["stage"]) == ("M0–M6", "Common bars")
    assert "COMMON_BARS" in (cases / "REPORTS/README.md").read_text(encoding="utf-8")


def test_the_check_of_all_records_has_its_own_place_and_is_listed(cases):
    place = folder.comparison(cases / "M1", folder.RECORDS, "Records")
    assert place.parent == cases / "REPORTS/ALL_LAYOUTS/EARTHQUAKE_RECORDS" and place.name.startswith("Records_")
    _write(place / "Record_Demands.xlsx")
    row, = [r for r in folder.write_index(cases / "REPORTS") if "EARTHQUAKE_RECORDS" in r["file"]]
    assert (row["layout"], row["stage"]) == ("M0–M6", "Earthquake records")
    assert "EARTHQUAKE_RECORDS" in (cases / "REPORTS/README.md").read_text(encoding="utf-8")


# --- the copy for GitHub --------------------------------------------------------------------------------------------------------

def _workbook(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("xl/sharedStrings.xml", f"<t>{text}</t>")
    return path


def test_the_public_copy_holds_no_private_path_and_no_node_table(cases, tmp_path):
    from tools import publish_reports as publish

    _workbook(cases / "Linear_review/20261223_2/M0-M6.xlsx", f"{cases}\\M1\\05_MRSM")
    _workbook(cases / "Linear_review/20261223_2/Extra.xlsx", "D:\\Other\\Users\\someone\\model.EDB")
    _write(cases / "Linear_review/20261223_2/Validation.csv", f"file\n{cases.parent}\\Other_Study\\M5\n".encode())
    _write(cases / "M1/09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261223_2/Joint_Checks.csv", b"node,x_m,ratio\n104,0,1.2\n")
    _write(cases / "Linear_review/20261223_2/Review.html", f'<a href="{(cases / "M1").as_uri()}/x.csv">x</a>'.encode())
    root = folder.collect(cases)["folder"]
    out = tmp_path / "repo" / "REPORTS"
    done = publish.publish(root, out)
    assert _files(out) == {
        "INDEX.csv", "README.md", "M1/1_GRAVITY/GRAVITY_1.0D_1.0L/Gravity_GRAVITY_1.0D_1.0L_Load_Path_Summary.csv",
        "M1/2_STATIC/LINEAR_FOUNDATION_ULS/ESM_ULS_E_X.csv", "M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx", "M1/3_MODAL/SLS/NBC105_Modal_V111.pdf",
        f"M1/6_NONLINEAR/{RUN}/RUN_REPORT_2/Run_Report.docx", f"M1/6_NONLINEAR/{RUN}/RESULT_BOOK/Result_Book.pdf",
        f"M1/6_NONLINEAR/{RUN}/CHECK_TABLES/Wall_Pier_Checks.csv", "M1/7_STEEL_DESIGN/Beam_Design.csv", "M1/8_CODE_CHECK/Code_Check.csv",
        "M1/8_LOAD_COMBINATIONS/Storey_Use.csv", "M1/8_STIFFNESS/Stiffness_Basis.xlsx", "ALL_LAYOUTS/SIZING_SCHEDULE/Sizing_Schedule.xlsx", "ALL_LAYOUTS/STIFFNESS/Stiffness_Basis.xlsx",
        "ALL_LAYOUTS/LAYOUT_COMPARISON/Layout_Comparison_XY/Layout_Comparison.csv", "ALL_LAYOUTS/LAYOUT_COMPARISON/Layout_Comparison_XY/Result_Book.pdf",
        "ALL_LAYOUTS/LINEAR_REVIEW/Review.html", "ALL_LAYOUTS/LINEAR_REVIEW/M0-M6.xlsx", "ALL_LAYOUTS/LINEAR_REVIEW/Validation.csv"}, (
        "trials, figures already in the Word file, node tables and model checks stay local")
    assert (out / "ALL_LAYOUTS/LINEAR_REVIEW/Validation.csv").read_bytes() == b"file\n../Other_Study\\M5\n"
    assert zipfile.ZipFile(out / "ALL_LAYOUTS/LINEAR_REVIEW/M0-M6.xlsx").read("xl/sharedStrings.xml") == b"<t>M1\\05_MRSM</t>"
    assert (out / "ALL_LAYOUTS/LINEAR_REVIEW/Review.html").read_bytes() == b'<a href="M1/x.csv">x</a>'
    assert [p for p in done["left_out"] if "Extra.xlsx" in p and "private" in p], "a file with a private path that cannot be shortened is left out and named"
    for row in csv.DictReader((out / "INDEX.csv").open(encoding="utf-8-sig")):
        assert row["sha256"] == hashlib.sha256((out / row["file"]).read_bytes()).hexdigest()


def test_a_second_publication_removes_only_its_own_old_files(cases, tmp_path):
    from tools import publish_reports as publish

    root, out = folder.collect(cases)["folder"], tmp_path / "REPORTS"
    publish.publish(root, out)
    _write(out / "NOTE.md", b"by hand")
    (root / "M1/8_CODE_CHECK/Code_Check.csv").unlink()
    publish.publish(root, out)
    assert not (out / "M1/8_CODE_CHECK/Code_Check.csv").exists() and (out / "NOTE.md").read_bytes() == b"by hand"


def test_a_named_folder_can_stay_out_of_the_public_copy(cases, tmp_path):
    from tools import publish_reports as publish

    root, out = folder.collect(cases)["folder"], tmp_path / "REPORTS"
    done = publish.publish(root, out, without=["Layout_Comparison_XY"])
    assert not (out / "ALL_LAYOUTS/LAYOUT_COMPARISON").exists() and (out / "ALL_LAYOUTS/LINEAR_REVIEW").is_dir()
    assert any("Layout_Comparison_XY" in p and "asked" in p for p in done["left_out"])


def test_a_publication_keeps_the_reports_of_other_studies(cases, tmp_path):
    from tools import publish_reports as publish

    root, out = folder.collect(cases)["folder"], tmp_path / "REPORTS"
    publish.publish(root, out)
    own = set(folder.index_rows(out))
    # A second study goes into its own folder and changes nothing of the first one.
    done = publish.publish(root, out, without=["1_GRAVITY", "2_STATIC"], study="Common_sizes")
    rows = folder.index_rows(out)
    added = {file for file in rows if file.startswith("STUDIES/Common_sizes/")}
    assert own < set(rows) and set(rows) == own | added and done["files"] == len(added)
    assert "STUDIES/Common_sizes/ALL_LAYOUTS/SIZING_SCHEDULE/Sizing_Schedule.xlsx" in added and not any("1_GRAVITY" in file for file in added)
    assert "`STUDIES/Common_sizes`" in (out / "README.md").read_text(encoding="utf-8")
    # Reports that somebody published from a folder that is not beside these cases stay too.
    _write(out / "ALL_LAYOUTS/LINEAR_REVIEW/Other/Checks.csv", b"a\n1\n")
    row = dict(rows["ALL_LAYOUTS/LINEAR_REVIEW/Review.html"], file="ALL_LAYOUTS/LINEAR_REVIEW/Other/Checks.csv", source="Elsewhere/Linear_review/1/Checks.csv")
    folder.save_index(out, [*rows.values(), row])
    (root / "M1/8_CODE_CHECK/Code_Check.csv").unlink()
    publish.publish(root, out)
    after = set(folder.index_rows(out))
    assert after == (own | added | {row["file"]}) - {"M1/8_CODE_CHECK/Code_Check.csv"} and all((out / file).is_file() for file in after)
    # A new publication of the study removes only the old files of that study.
    publish.publish(root, out, without=["1_GRAVITY", "2_STATIC", "3_MODAL"], study="Common_sizes")
    assert after - set(folder.index_rows(out)) == {f for f in added if "3_MODAL" in f} | {"STUDIES/Common_sizes/M1/8_CODE_CHECK/Code_Check.csv"}
    with pytest.raises(ValueError, match="study"):
        publish.publish(root, out, study="../outside")


def test_tracked_reports_match_their_index():
    index = ROOT / "REPORTS" / "INDEX.csv"
    rows = list(csv.DictReader(index.open(encoding="utf-8-sig")))
    held = _files(ROOT / "REPORTS") - {"INDEX.csv", "README.md"}
    assert held == {r["file"] for r in rows} and {r["layout"] for r in rows} >= {f"M{n}" for n in range(7)}
    for row in rows:
        assert hashlib.sha256((ROOT / "REPORTS" / row["file"]).read_bytes()).hexdigest() == row["sha256"], row["file"]
