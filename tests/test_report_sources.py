"""Citations of the reports: clause pages, papers, comment tags and the shared results tab. No solver is started."""
import csv
import json
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.nbc105 import case_check
from components.nbc105.normative_register import load_register
from components.nonlinear_time_history import result_book
from components.validation import report_sources as sources

ROOT = Path(__file__).resolve().parents[1]
TAG = re.compile(r"\[REF (NBC ?105[^\]]*)\]")
PRINTED = re.compile(r"pp?\.\s?(\d+(?:\s?[-–,]\s?\d+)*)")


@pytest.fixture(scope="module")
def register():
    """First and last printed page of every clause, with its sub-clauses."""
    found = {}
    for row in load_register():
        if not row["printed_page"].isdigit():
            continue
        parts = row["subclause"].split(".")
        for k in range(1, len(parts) + 1):
            low, high = found.get(".".join(parts[:k]), (999, 0))
            found[".".join(parts[:k])] = min(low, int(row["printed_page"])), max(high, int(row["printed_page"]))
    return found


def _plain(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def test_clause_pages_agree_with_the_register(register):
    for clause, pages in sources.PAGES.items():
        whole = re.sub(r"\(.*", "", clause)
        low, high = register[whole]
        assert low <= pages[0] <= pages[1] <= high, clause
        if whole == clause:
            assert pages == (low, high), clause


@pytest.mark.parametrize("clause, page", [
    ("5.5.3", "p. 37"), ("7", "pp. 40–41"), ("9.3", "pp. 45–48"), ("9.3.2.3(c)", "p. 47"), ("A 5.2", "pp. 76–77"), ("A 5.2(3)", "p. 77"), ("A 5.1(3)", "p. 76"),
    ("A 4.2-4.3", "pp. 64–70"), ("A 5.2 comparison", "pp. 76–77"), ("Annex A", "pp. 53–80"), ("numerical", ""), ("IS 16700 8.5.8", ""), ("IS 800 7.1", ""), ("", "")])
def test_page_of_a_clause(clause, page):
    assert sources.clause_page(clause) == page


def test_clause_label_names_the_code_the_clause_and_the_page():
    assert sources.nbc("5.5.3") == "NBC 105:2025 §5.5.3, p. 37"
    assert sources.nbc("A 5.2(3)") == "NBC 105:2025 Annex A §5.2(3), p. 77"
    with pytest.raises(ValueError, match="99.9"):
        sources.nbc("99.9")


def test_listed_clauses_have_the_printed_title_table_and_figure():
    rows = load_register()
    titles = {r["subclause"]: r["topic"] for r in rows if r["kind"] == "CLAUSE"}
    items = {re.match(r"(Table|Figure) [A-Z]?-?\d+-\d+", r["locator"])[0]: int(r["printed_page"]) for r in rows
             if r["kind"] in ("TABLE", "FIGURE") and re.match(r"(Table|Figure) [A-Z]?-?\d+-\d+", r["locator"]) and not r["subclause"].startswith("A")}
    for c in sources.CLAUSES:
        assert _plain(c.title).startswith(_plain(titles[re.sub(r"\(.*", "", c.clause).replace("A ", "A.")])), c.clause
        for name, page in re.findall(r"(?<!Annex A )((?:Table|Figure) \d+-\d+), p\. (\d+)", c.item):
            assert items[name] == int(page), c.item
        assert c.link.startswith("https://") and "#page=" in c.link


def test_the_soft_storey_rule_is_in_the_list_of_sources():
    row = next(c for c in sources.CLAUSES if c.clause == "5.4.1.2")
    assert (row.label, row.page, row.title) == ("§5.4.1.2", "p. 33", "Soft Story")


def test_papers_agree_with_the_literature_index():
    with (ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").open(encoding="utf-8-sig", newline="") as stream:
        index = {r["ID"]: r for r in csv.DictReader(stream)}
    assert len({p.key for p in sources.PAPERS}) == len(sources.PAPERS) >= 20
    for p in sources.PAPERS:
        row = index[p.key]
        assert _plain(p.title) == _plain(row["Title"].split(" (")[0]) or _plain(p.title) in _plain(row["Title"]), p.key
        assert p.doi.lower() == row["DOI"].lower(), p.key
        assert _plain(p.authors.split(",")[0].rsplit(" ", 1)[0]) in _plain(row["Authors"]), p.key
        assert p.year in row["Publication_date_or_status"] + row["Journal_or_report"], p.key
        assert p.use and p.where and p.published and p.link.startswith("https://"), p.key


def test_guide_lists_every_source():
    text = (ROOT / "docs/source/components/validation/report_sources.py.md").read_text(encoding="utf-8")
    for row in sources.CLAUSES:
        assert f"{row.label} | {row.page}" in text, row.clause
    for p in sources.PAPERS:
        assert p.title in text and p.link in text and p.where in text, p.key


def test_every_code_tag_that_names_a_clause_names_its_printed_page(register):
    """[REF NBC105-2025 §x] without a page sends the reader through a 138 page file."""
    missing, wrong = [], []
    files = [*ROOT.glob("*.py"), *(ROOT / "components").rglob("*.py"), *(ROOT / "tools").rglob("*.py")]
    for path in files:
        for tag in TAG.findall(path.read_text(encoding="utf-8", errors="replace")):
            tag = " ".join(tag.split())
            if "§" not in tag and "Table" not in tag:
                continue
            printed = PRINTED.findall(tag)
            if not printed:
                missing.append(f"{path.relative_to(ROOT).as_posix()}: {tag}")
                continue
            single = re.fullmatch(r"NBC ?105[-:]2025 (Annex ([AB]) )?§(\d+(?:\.\d+)*)[^§;]*", tag)
            clause = single and ".".join(filter(None, (single[2], single[3])))
            if clause in register:
                low, high = register[clause]
                pages = [int(n) for n in re.findall(r"\d+", printed[0])]
                if min(pages) > high or max(pages) < low:
                    wrong.append(f"{path.relative_to(ROOT).as_posix()}: {tag} is on {low}-{high}")
    assert not missing, "\n".join(missing[:20])
    assert not wrong, "\n".join(wrong[:20])


def test_code_tags_of_papers_carry_an_index_number_or_a_doi():
    short = re.compile(r"\[REF ([^\]]*(?:Uang & Bertero|Christopoulos & Filiatrault|Zareian & Medina|Charney 2008|Mander[^\]]{0,24}\(1988\)|Newmark 1959|Popovics 1973|Malik 2023|PEER TBI 2017)[^\]]*)\]")
    bare = [f"{path.relative_to(ROOT).as_posix()}: {tag}" for path in (ROOT / "components").rglob("*.py")
            for tag in short.findall(path.read_text(encoding="utf-8", errors="replace")) if not re.search(r"\bL\d{3}\b", tag)]
    assert not bare, "\n".join(bare[:20])


def test_code_check_rows_name_the_printed_page(tmp_path):
    rows = case_check.static_rows(tmp_path, "x") + case_check.design_rows(tmp_path, "x") + case_check.history_rows(tmp_path, "x")
    found = {r["clause"]: r["source"] for r in rows}
    assert found["main code §5.5.3"] == "NBC 105:2025, p. 37" and found["main code §9.3.2.3(c)"] == "NBC 105:2025, p. 47" and found["Annex A"] == "NBC 105:2025, pp. 53–80"
    assert all(r["source"] for r in rows)
    assert case_check._row("NLTHA", "coupling beams", "Naish 2013 Table 5", "0", "0", True)["source"] == "doi:10.14359/51686161"
    assert case_check._row("Design", "x", "IS 16700 8.5.8", "0", "0", True)["source"] == "not NBC, side reference"


# --- the results tab ------------------------------------------------------------------------------------------------------------

@pytest.fixture
def case_folder(tmp_path):
    """One case with a reported run, a run without report, a comparison and a code check."""
    runs = tmp_path / "M1" / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER"
    for name, reports in (("M1_Kobe_XY_ULS_1_1", ("RUN_REPORT", "RUN_REPORT_2")), ("M1_Kobe_YX_ULS_2_2", ())):
        (runs / name).mkdir(parents=True)
        (runs / name / "Inputs.json").write_text(json.dumps({"plan": {"beam_axial": 1. if "XY" in name else .001}}))
        if reports:
            (runs / name / "Completed.json").write_text("{}")
        for report in reports:
            (runs / name / report / "figures").mkdir(parents=True)
            for file in ("Run_Report.xlsx", "Run_Report.docx", *(f"figures/{n}.png" for n in ("07_Base_Shear_Roof", "19_Yield_Sequence", "25_Softening"))):
                (runs / name / report / file).write_bytes(b"x")
    book = tmp_path / "Layout_Comparison_XY"
    book.mkdir()
    (book / "Result_Book.pdf").write_bytes(b"x")
    (book / "Layout_Comparison.csv").write_text("layout")
    check = tmp_path / "M1" / case_check.FOLDER / "20261224_120000"
    check.mkdir(parents=True)
    (check / "Code_Check.csv").write_text("group")
    return tmp_path / "M1"


def test_saved_results_are_listed_with_their_newest_report(case_folder):
    from components.ui import studio_results as tab

    rows = tab.saved_results({"M1": case_folder})
    by = {(r["layout"], r["title"]): r["path"] for r in rows}
    assert by["M1", "Excel report · Kobe XY ULS"].parent.name == "RUN_REPORT_2"
    assert by["M1", "Word report · Kobe XY ULS"].name == "Run_Report.docx"
    assert by["M1", "Code check table, NBC 105:2025"].name == "Code_Check.csv"
    assert by["M0–M6", "Layout comparison · Layout_Comparison_XY"].name == "Result_Book.pdf"
    titles = {n: t for n, t, _ in result_book.FIGURES}
    for name in ("07_Base_Shear_Roof", "19_Yield_Sequence", "25_Softening"):
        assert name in titles and by["M1", f"{titles[name]} · Kobe XY ULS"].name == f"{name}.png"
    assert not [r for r in rows if "YX" in r["title"]], "a run without a report has nothing to open"
    assert {r["basis"] for r in rows if "report" in r["title"]} == {"Beams held by the rigid floor"}
    assert all(r["path"].is_file() and r["saved"] for r in rows)


def test_the_table_shows_every_stage_and_prefers_the_file_in_the_reports_folder(case_folder):
    from components.ui import studio_results as tab
    from components.validation import report_folder

    excel = case_folder / "04_MODAL/RUNS/ULS/20261223T1/03_EXCEL/NBC105_Modal_V111.xlsx"
    excel.parent.mkdir(parents=True)
    excel.write_bytes(b"x")
    paths = lambda: {r["title"]: r["path"] for r in tab.saved_results({"M1": case_folder})}
    title = "Excel report · Modal analysis · ULS · NBC105 Modal V111"
    assert paths()[title] == excel and "REPORTS" not in {p.name for p in case_folder.parent.iterdir()}, "looking at the table copies nothing"
    root = report_folder.collect(case_folder)["folder"]
    now = paths()
    assert now[title] == root / "M1/3_MODAL/ULS/NBC105_Modal_V111.xlsx"
    assert now["Excel report · Kobe XY ULS"] == root / "M1/6_NONLINEAR/M1_Kobe_XY_ULS_1_1/RUN_REPORT_2/Run_Report.xlsx"
    assert now["Layout comparison · Layout_Comparison_XY"] == root / "ALL_LAYOUTS/LAYOUT_COMPARISON/Layout_Comparison_XY/Result_Book.pdf"
    assert len(now) == len(tab.saved_results({"M1": case_folder})), "no report is listed twice"


def test_short_trials_stand_below_every_result(case_folder):
    from components.ui import studio_results as tab

    trial = case_folder / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/M1_Kobe_XY_ULS_9_9"
    (trial / "RUN_REPORT").mkdir(parents=True)
    (trial / "RUN_REPORT/Run_Report.docx").write_bytes(b"x")
    (trial / "Inputs.json").write_text(json.dumps({"plan": {"duration_s": 1.}}))
    (trial / "Completed.json").write_text("{}")
    rows = [r for r in tab.saved_results({"M1": case_folder}) if r["layout"] == "M1"]
    assert rows[-1]["basis"].endswith("1 s trial") and rows[-2]["title"].startswith("Code check table") and rows[0]["basis"] == "Beams held by the rigid floor"


def test_the_reports_folder_command_collects_the_study_of_the_case(case_folder):
    from components.ui import studio_results as tab

    assert tab.collect_command(case_folder)[-3:] == ["-m", "components.validation.report_folder", str(case_folder)]


def test_a_run_with_released_beams_and_an_unfinished_record_is_named(case_folder):
    from components.ui import studio_results as tab

    run = next(case_folder.glob("*/*/M1_Kobe_YX*"))
    (run / "RUN_REPORT").mkdir()
    (run / "RUN_REPORT" / "Run_Report.docx").write_bytes(b"x")
    assert [r["basis"] for r in tab.saved_results({"M1": case_folder}) if "YX" in r["title"]] == ["Released beams, record not finished"], "a stopped run must not look like a full one"


def test_a_short_trial_shows_its_length(case_folder):
    from components.ui import studio_results as tab

    run = next(case_folder.glob("*/*/M1_Kobe_XY*"))
    (run / "Inputs.json").write_text(json.dumps({"plan": {"beam_axial": 1e-5, "duration_s": 5.0}}))
    assert {r["basis"] for r in tab.saved_results({"M1": case_folder}) if "report" in r["title"]} == {"Released beams, 5 s trial"}


def test_a_case_without_results_gives_an_empty_list(tmp_path):
    from components.ui import studio_results as tab

    (tmp_path / "M0").mkdir()
    assert tab.saved_results({"M0": tmp_path / "M0"}) == []


def test_source_search_finds_clauses_papers_and_authors():
    from components.ui import studio_results as tab

    every = tab.source_rows()
    assert len(every) == len(sources.CLAUSES) + len(sources.PAPERS)
    assert [r["where"] for r in tab.source_rows("inter-story")] == ["§5.5.3, p. 37"]
    assert {r["authors"] for r in tab.source_rows("naish")} == {"Naish D., Fry A., Klemencic R., Wallace J."}
    assert tab.source_rows("10.14359/51686161")[0]["link"] == "https://doi.org/10.14359/51686161"
    assert tab.source_rows("no such words") == []


def test_all_three_applications_open_the_results_tab(tmp_path, monkeypatch):
    from components.ui import opensees_studio_module as module, opensees_studio_native as native, studio_device_workflow as flow

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64, source_edb_sha256="c" * 64, can_launch_analyses=True)
    show = Mock()
    monkeypatch.setattr(flow, "open_workflow", show)
    module._launch_analysis("parent", case, flow.RESULTS_ACTION)
    show.assert_called_once_with("parent", case, tab=7)
    assert native._ANALYSIS_ACTIONS[flow.RESULTS_ACTION] == flow.RESULTS_LABEL
    for file, words in (("components/nonlinear_time_history/runner_and_gui.py", f'self._open_damped_nltha("{flow.RESULTS_ACTION}")'),
                        ("components/ui/opensees_studio_module.py", "devices_ui.RESULTS_ACTION)"), ("components/ui/opensees_studio_native.py", "(devices_ui.RESULTS_ACTION, ")):
        assert words in (ROOT / file).read_text(encoding="utf-8"), file


def test_the_newest_openseespy_script_of_each_layout_is_listed(tmp_path):
    from components.model import direct_script
    from components.ui import studio_results

    case = tmp_path / "Study" / "M3"
    for stamp in ("1700000000000000000_1", "1800000000000000000_1"):
        script = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / f"M3_Kobe_XY_ULS_{stamp}" / "NONLINEAR_RC/XY" / direct_script.NAME
        script.parent.mkdir(parents=True)
        script.write_text("import openseespy.opensees as ops\n", encoding="utf-8")
    rows = [r for r in studio_results.saved_results({"M3": case}) if r["path"].suffix == ".py"]
    assert [(r["layout"], r["title"]) for r in rows] == [("M3", "OpenSeesPy script · Kobe XY ULS")]
    assert "1800000000000000000" in str(rows[0]["path"])


def test_a_script_is_shown_and_never_started(tmp_path, monkeypatch):
    from components.ui import studio_results

    started, shown = [], []
    monkeypatch.setattr(studio_results.os, "startfile", started.append, raising=False)
    monkeypatch.setattr(studio_results.subprocess, "Popen", shown.append)
    studio_results.open_result(tmp_path / "Direct_OpenSeesPy_Model.py")
    studio_results.open_result(tmp_path / "Report.docx")
    assert shown == [["notepad.exe", str(tmp_path / "Direct_OpenSeesPy_Model.py")]]
    assert started == [tmp_path / "Report.docx"]

@pytest.mark.parametrize("clause, name", [
    ("5.2", "main code §5.2"), ("A 5.2", "Annex A §5.2"), ("A 5.1(3), 5.6(1)", "Annex A §5.1(3), 5.6(1)"), ("A 5.2 comparison", "Annex A §5.2 comparison"),
    ("9.3.2.3(c)", "main code §9.3.2.3(c)"), ("IS 16700 8.5.8", "IS 16700 8.5.8"), ("numerical", "numerical")])
def test_a_clause_name_says_main_code_or_annex(clause, name):
    """§5.2 of the main code is the seismic weight. §5.2 of Annex A is the wall shear. A table has to say which one it means."""
    assert sources.clause_name(clause) == name


def test_two_clauses_of_one_check_have_both_pages():
    assert sources.clause_page("A 5.1(3), 5.6(1)") == "p. 76 and p. 79"
