"""The report shows one bar schedule and the checks of every layout. [REF docs/source/components/nbc105/common_design_report.py.md]"""
import copy

import pytest

from components.nbc105 import common_design as common
from components.nbc105 import common_design_report as report
from components.nbc105.reinforcement_design import design_braces
from tests.test_common_design import _part


def _layouts():
    parts = {"M0": _part(1.), "M1": _part(1.2)}
    members = common.design_members(parts)
    out = {}
    for name, part in parts.items():
        rows = [dict(state=s, case=c, group="RC beams", checked=2, passed=2, highest_use=u, member="B1", storey=1, combination="", result="PASS")
                for s, c, u in (("ULS", "ULS_GRAVITY", .4), ("ULS", "ESM_ULS_1", .8), ("ULS", "MRSM_ULS_1", .9), ("SLS", "MRSM_SLS_1", .7))]
        history = dict(records=list("ABCDEFGH"), drift=dict(X=.005, Y=.006), rows=[dict(group="RC beams", checked=2, passed=2, highest_use=.6, result="PASS")])
        design = dict(copy.deepcopy(members), braces=design_braces(part.payload, part.actions, part.place), slabs=[], dampers=[], common_bars=dict(layouts=["M0", "M1"]))
        out[name] = report.Layout(part.payload, design, copy.deepcopy(design), rows, history)
    return out


def test_the_uses_of_every_method_stand_side_by_side():
    use, = report.uses(_layouts())["RC beams"]["M0"],
    assert use == dict(Gravity=.4, ESM=.8, MRSM=.9, SLS=.7, LTHA=.6)


def test_the_report_also_shows_the_use_under_the_design_rules(tmp_path):
    """A column beside braces works harder under the raised brace force of Annex B §6.2 than under the forces of its layout."""
    from docx import Document

    layouts = _layouts()
    layouts["M1"].design["columns"][0]["use"] = .987
    assert report.design_uses(layouts)["RC columns"] == .987
    row, = [r for r in {t.name: t for t in report.tables(layouts)}["Design rules"].rows if r["group"] == "RC columns"]
    assert row["use"] == .987
    doc = Document(report.write(layouts, tmp_path / "Report") / "Common_Bars.docx")
    cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
    assert "0.99" in cells
    assert "in all checks" not in "\n".join(p.text for p in doc.paragraphs)


def test_the_schedule_holds_each_member_once_with_its_bars():
    tables = {t.name: t for t in report.tables(_layouts())}
    design = _layouts()["M0"].design
    assert len(tables["Beams"].rows) == len(design["beams"]) and len(tables["Columns"].rows) == len(design["columns"])
    assert tables["Walls"].rows[0]["vertical"] == design["walls"][0]["vertical_steel_mm2"]
    assert "T" in tables["Beams"].rows[0]["top"] and tables["Coupling beams"].rows[0]["bars"]


def test_the_steel_weight_counts_every_metre_of_bar():
    layout = _layouts()["M0"]
    weight = report.steel_t(layout.payload, layout.design)
    column = layout.design["columns"][0]
    assert weight["Columns"] == pytest.approx(2 * column["steel_ratio"] * 1.1 ** 2 * 3.8 * 7.85)
    beam = layout.design["beams"]
    assert weight["Beams"] == pytest.approx(sum((r["top"][0] * r["top"][1] ** 2 + r["bottom"][0] * r["bottom"][1] ** 2) for r in beam) / len(beam) * 3.14159265 / 4e6 * 6 * 7.85, rel=.35)


def test_a_layout_with_other_bars_or_without_a_check_is_refused():
    layouts = _layouts()
    layouts["M1"].design["walls"][0]["web_bars"] = [99, 100.]
    with pytest.raises(ValueError, match="walls"):
        report.tables(layouts)
    layouts = _layouts()
    layouts["M1"] = layouts["M1"]._replace(history=None)
    with pytest.raises(ValueError, match="M1"):
        report.tables(layouts)


def test_the_workbook_and_the_word_report_are_written(tmp_path):
    from docx import Document
    from openpyxl import load_workbook

    out = report.write(_layouts(), tmp_path / "Report")
    book = load_workbook(out / "Common_Bars.xlsx")
    assert {"Result", "Beams", "Columns", "Walls", "Coupling beams", "Steel weight", "Method"} <= set(book.sheetnames)
    text = "\n".join(p.text for p in Document(out / "Common_Bars.docx").paragraphs)
    assert "same" in text and "§8.1.3" in text


def test_the_word_report_names_the_one_bar_setup_of_the_walls(tmp_path):
    from docx import Document
    from components.nbc105.reinforcement_design import SAME_WALL_BARS

    layouts = _layouts()
    for one in layouts.values():
        one.design["common_bars"]["wall_bars"] = [dict(bars) for bars in SAME_WALL_BARS]
    out = report.write(layouts, tmp_path / "Report")
    text = "\n".join(p.text for p in Document(out / "Common_Bars.docx").paragraphs)
    assert "All shear walls have the same bars. storeys 1 to 5: web 20 mm at 100 mm, wall ends 12 bars of 32 mm for each 400 mm" in text
    assert "storey 6 and above: web 20 mm at 100 mm, wall ends 18 bars of 16 mm for each 400 mm" in text


def test_the_report_names_the_steel_plates_and_their_weight(tmp_path):
    from docx import Document

    layouts = _layouts()
    assert report.plates_of_walls(layouts) == "" and "plate" not in {c.key for c in {t.name: t for t in report.tables(layouts)}["Walls"].columns}
    for one in layouts.values():
        for row in one.design["walls"]:
            row["plate_mm"] = 25.
    walls = {t.name: t for t in report.tables(layouts)}["Walls"]
    assert {r["plate"] for r in walls.rows} == {25.} and "plate" in {c.key for c in walls.columns}
    first = layouts["M0"].design["walls"]
    levels = [[float(v) for v in r["pier"].split("_")[1].lstrip("Z").split("-")] for r in first]
    tonnes = sum(25. * r["length_mm"] / 1e6 * (high - low) for r, (low, high) in zip(first, levels)) * 7.85
    word = Document(report.write(layouts, tmp_path / "Report") / "Common_Bars.docx")
    assert f"steel plate of 25 mm in the middle at every storey, {tonnes:,.0f} t in each layout" in "\n".join(p.text for p in word.paragraphs)
    assert any("Eq. H6-1" in cell.text for table in word.tables for row in table.rows for cell in row.cells)


def test_walls_and_coupling_beams_are_listed_code_by_code(tmp_path):
    """NBC and AISC decide. ACI 318 and IS 16700 stand beside them. Every value comes from the saved design of the layout."""
    from docx import Document

    layouts = _layouts()
    for one in layouts.values():
        for row in one.design["walls"]:
            row.update(plate_mm=25., plate_share=dict(V=.5, N=.5), plate_shear_kN=2 * row["V_kN"], plate_shear_use=.25, plate_use=.4)
    codes = {r["rule"]: r for r in {t.name: t for t in report.tables(layouts)}["Codes"].rows}
    wall = codes["Wall shear stress, concrete part"]
    assert wall["use"] == pytest.approx(max(r["shear_use"] for r in layouts["M1"].design["walls"])) and wall["role"] == "Decides"
    assert wall["over"] == f"0 of {len(layouts['M1'].design['walls'])}"
    assert "Annex A §5.2, pp. 76–77" in wall["source"]
    assert codes["Steel plate, its own part"]["use"] == .4 and codes["Whole wall shear on the plate alone"]["use"] == pytest.approx(.75)
    assert {codes[k]["role"] for k in codes if "ACI" in codes[k]["source"] or "IS 16700" in codes[k]["source"]} == {"Side value"}
    word = Document(report.write(layouts, tmp_path / "Report") / "Common_Bars.docx")
    assert "Code by code" in [p.text for p in word.paragraphs]


def test_missing_checks_run_once_for_each_layout_before_the_report(monkeypatch, tmp_path):
    from components.linear_time_history import member_check
    from components.nbc105 import combination_checks
    from components.ui import studio_damped_nltha as ui

    cases, ran = [("M0", tmp_path / "M0", "a"), ("M1", tmp_path / "M1", "b")], []
    monkeypatch.setattr(ui, "layout_cases", lambda folder: cases)
    monkeypatch.setattr(report.design, "latest_design", lambda root, digest: root / "T2" / report.design.DESIGN)
    monkeypatch.setattr(combination_checks, "latest", lambda root, digest: dict(design="T2" if root.name == "M0" else "T1"))
    monkeypatch.setattr(member_check, "latest", lambda root, digest: None)
    report.check(tmp_path, runner=lambda command: ran.append((command[-2].rsplit(".", 1)[1], command[-1])) or 0)
    assert sorted(ran) == [("combination_checks", str(tmp_path / "M1")), ("member_check", str(tmp_path / "M0")), ("member_check", str(tmp_path / "M1"))]


def test_the_button_also_checks_and_writes_the_report(tmp_path):
    from components.ui.studio_damped_nltha import common_command

    assert common_command(tmp_path / "M0")[-2:] == [str(tmp_path), "--report"]
