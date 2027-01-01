"""One earthquake with all layouts and both directions side by side. No solver is started. [REF docs/source/tests/test_set_report.py.md]"""
import csv
import json

import pytest

from components.nonlinear_time_history import run_page, set_report

STOREYS = 2
PLAN = [dict(layout=m, event="Kobe", orientation=o, part="1", start_s="1.28", end_s="8.78") for o in ("XY", "YX") for m in ("M0", "M1")]
LINEAR = [dict(member="Beams", check="Bending", basis="IS 456:2000", layout=m, method=method, use=u + .05 * (m == "M1"))
          for m in ("M0", "M1") for method, u in (("Gravity", .3), ("ESM_SLS", .7), ("ESM_ULS", .9), ("MRSM_SLS", .6), ("MRSM_ULS", .8))]
LINKS = [dict(kind=k, url=f"https://example.org/{k[:4]}", sha256="a" * 64, bytes=1000) for k in ("Excel workbook", "Word report")]


def _page(folder, layout, direction, use):
    page = folder / f"01_{layout}_Kobe_{direction}"
    page.mkdir(parents=True)
    values = dict(layout=layout, event="Kobe", direction=direction, part=1, full_record=False, start_s=1.28, length_s=7.5, record_s=40., accepted_steps=750, damping_percent=2.5,
                  model_sha256="b" * 64, highest_use=use, highest_check="beam_shear_expected", above=["beam_shear_expected"] if use > 1 else [], archive=dict(url="https://example.org/zip", sha256="c" * 64, bytes=9),
                  reports=LINKS, edition=run_page.EDITION)
    for a, k in (("X", 1.), ("Y", 2.)):
        values.update({f"top_{a}_mm": 100 * k * use, f"top_{a}_at_s": 3., f"drift_{a}_percent": k * use, f"base_shear_{a}_kN": 5e4 * k})
    (page / "Values.json").write_text(json.dumps(values), encoding="utf-8")
    run_page._csv(page / "Checks.csv", [dict(check="beam_shear_expected", member_kind="Beams", title="Shear", demand=use * 1000, limit=1000., unit="kN", use=use, storey=2, member="b7",
                                             counts="decides", basis="IS 456:2000 §40")])
    run_page._csv(page / "Storeys.csv", [dict(storey=s, drift_X=.01 * s, drift_Y=.005 * s, limit=.025, disp_X=10 * s * use, disp_Y=5 * s, total_VX_kN=100 / s, total_VY_kN=50 / s)
                                         for s in range(1, STOREYS + 1)])
    run_page._csv(page / "Member_Peaks.csv", [dict(members="Beams", action="Torsion", unit="kN·m", peak=100 * use, storey=1, member="b1"),
                                              dict(members="Steel plates", action="Out-of-plane shear", unit="kN", peak=3., storey=2, member="p1")])
    run_page._csv(page / "Concrete_Strengths.csv", [dict(element="Columns", size="1300 × 1300", cylinder_MPa=36., fcc_low_MPa=56.4)])


@pytest.fixture
def pages(tmp_path):
    folder = tmp_path / "Runs"
    for layout, direction, use in (("M0", "XY", .8), ("M1", "XY", .9), ("M0", "YX", .7)):
        _page(folder, layout, direction, use)
    return folder


def test_a_set_names_the_finished_and_the_waiting_runs(pages, tmp_path):
    found = set_report.load(pages, PLAN, "Kobe", LINEAR)
    assert (found["finished"], found["total"], found["complete"]) == (3, 4, ["XY"])
    set_report.write_page(found, tmp_path / "Sets" / "Kobe", runs="../../Runs")
    text = (tmp_path / "Sets" / "Kobe" / "README.md").read_text(encoding="utf-8")
    assert "3 of 4" in text and "M1 YX" in text and "1.28 to 8.78 s of 40 s" in text and "../../Runs/01_M0_Kobe_XY/README.md" in text
    assert "no design approval" in text and str(tmp_path) not in text
    assert {"Drift_XY.png", "Movement_XY.png", "Use.png", "Response.png", "Methods.csv", "Checks.csv", "Member_Peaks.csv"} <= {p.name for p in (tmp_path / "Sets" / "Kobe").iterdir()}


def test_every_member_has_gravity_static_spectrum_and_time_history_side_by_side(pages):
    tables = {t.name: t for t in set_report.tables(set_report.load(pages, PLAN, "Kobe", LINEAR))}
    first, second = tables["All methods"].rows
    assert (first["member"], first["layout"], first["Gravity"], first["ESM_ULS"], first["MRSM_ULS"], first["NLTHA"], first["largest"], first["result"]) == (
        "Beams", "M0", .3, .9, .8, .8, .9, "Met")
    assert second["layout"] == "M1" and second["largest"] == pytest.approx(.95)
    peak = next(r for r in tables["Member peaks"].rows if r["action"] == "Torsion (kN·m)")
    assert (peak["M0"], peak["M1"], peak["largest"], peak["where"]) == (pytest.approx(80), pytest.approx(90), pytest.approx(90), "M1 XY, storey 1, b1")
    assert [r["state"] for r in tables["Runs"].rows] == ["Finished", "Finished", "Finished", "Waiting"]
    assert tables["Drift"].rows[1]["M0_XY_X"] == pytest.approx(2.) and "M1_YX_X" not in tables["Drift"].rows[0]


def test_a_check_above_its_limit_is_never_called_met(pages):
    _page(pages, "M1", "YX", 1.2)
    found = set_report.load(pages, PLAN, "Kobe", LINEAR)
    assert found["complete"] == ["XY", "YX"]
    row = next(r for r in {t.name: t for t in set_report.tables(found)}["All methods"].rows if r["layout"] == "M1")
    assert row["result"] == "ABOVE LIMIT" and row["NLTHA"] == 1.2


RESULTS = dict(
    Checks=[dict(layout=m, event="Kobe", direction="XY", part="1", member=kind, compared=title, check=name, use=str(u), storey="6", place="c9")
            for m in ("M0", "M1") for kind, title, name, u in (("Beams", "Shear and torsion over the real strength of the hoops", "beam_shear_expected", .8),
                                                               ("Columns", "Axial force over 0.80 P0", "axial_use", .95), ("Joints", "Shear over the strength", "joint_shear", .4))],
    Linear=[{"layout": m, "state": state, "use_Beams": use, "use_Shear walls": "0.7", "use_Steel braces": ""} for m in ("M0", "M1") for state, use in (("ULS", "0.9"), ("SLS", ""))])


def test_the_set_takes_every_check_of_the_results(pages, tmp_path):
    """The highest check of M5 Chi-Chi XY on 1 January 2027, axial force, is no check of the run report. The page of the set could not name it."""
    path = pages / "01_M0_Kobe_XY/Values.json"
    path.write_text(json.dumps(dict(json.loads(path.read_text(encoding="utf-8")), highest_use=.95, highest_check="axial_use", highest_name="Columns: axial force over 0.80 P0")), encoding="utf-8")
    plain = {t.name: t for t in set_report.tables(set_report.load(pages, PLAN, "Kobe"))}
    assert plain["Runs"].rows[0]["check"] == "Columns: axial force over 0.80 P0"                    # also without the results table
    found = set_report.load(pages, PLAN, "Kobe", results=RESULTS)
    tables = {t.name: t for t in set_report.tables(found)}
    checks = {r["title"]: r for r in tables["Nonlinear checks"].rows}
    axial = checks["Axial force over 0.80 P0"]
    assert (axial["member"], axial["M0"], axial["largest"], axial["counts"]) == ("Columns", .95, .95, "Decides") and "22.4.2" in axial["basis"] and "c9" in axial["where"]
    rows = {(r["member"], r["layout"]): r for r in tables["All methods"].rows}
    assert rows["Joints", "M1"]["NLTHA"] == .4 and rows["Columns", "M0"]["largest"] == .95
    assert rows["Beams", "M0"]["Linear"] == .9 and rows["Walls", "M0"]["Linear"] == .7 and ("Braces", "M0") not in rows
    names = [c.key for c in tables["All methods"].columns]
    assert "Linear" in names and not {"Gravity", "ESM_ULS"} & set(names)                            # no empty columns
    set_report.write_page(found, tmp_path / "Sets/Kobe", runs="../../Runs")
    assert "Axial force over 0.80 P0" in (tmp_path / "Sets/Kobe/README.md").read_text(encoding="utf-8")


def test_a_check_above_one_that_only_the_results_have_is_named(pages):
    path = pages / "01_M0_Kobe_XY/Values.json"
    path.write_text(json.dumps(dict(json.loads(path.read_text(encoding="utf-8")), highest_use=1.1, highest_check="axial_use", above=["axial_use"])), encoding="utf-8")
    found = set_report.load(pages, PLAN, "Kobe", results=RESULTS)
    assert "M0 XY, columns, axial force over 0.80 p0" in set_report._verdict(found)


def test_excel_and_word_hold_the_set(pages, tmp_path):
    openpyxl, docx = pytest.importorskip("openpyxl"), pytest.importorskip("docx")
    pytest.importorskip("xlsxwriter")
    found = set_report.load(pages, PLAN, "Kobe", LINEAR)
    set_report.write_page(found, tmp_path / "page", runs="../../Runs")
    book, word = set_report.write_office(found, tmp_path / "office", tmp_path / "page", notes=["A note of the study."])
    values, formulas = (openpyxl.load_workbook(book, data_only=d) for d in (True, False))
    sheet = formulas["All methods"]
    head = [c.value for c in sheet[4]]
    at = head.index("Largest use") + 1
    assert str(sheet.cell(5, at).value).startswith("=MAX(") and values["All methods"].cell(5, at).value == pytest.approx(.9)
    assert formulas["Runs"].cell(5, [c.value for c in formulas["Runs"][4]].index("Excel workbook") + 1).hyperlink.target == LINKS[0]["url"]
    text = "\n".join(p.text for p in docx.Document(word).paragraphs)
    assert "Kobe" in text and "A note of the study." in text and "3 of 4" in text and len(docx.Document(word).tables) >= 4
