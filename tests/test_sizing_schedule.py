"""One table of member sizes by storey for all layouts. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
import copy

import openpyxl
import pytest

from components.nbc105 import sizing_schedule as sizing

LEVELS = [3.8, 7.6]


def _layout(name, *, brace="400*400*20 SHS", wall=500., beam=1000., use=.9, slab=.15):
    hoops = dict(hoop_mm=10., legs=4, spacing_mm=100.)
    design = dict(beams=[], columns=[], walls=[], coupling_beams=[], braces=[])
    for z in LEVELS:
        low = round(z - 3.8, 3)
        design["beams"].append(dict(beam="B1", z_m=z, width_mm=480., depth_mm=beam, top=[9, 16., 1], bottom=[3, 25., 1], hoops=hoops, use=use, reason=""))
        design["columns"].append(dict(column="C1", z_m=low, size_mm=1100., bars=16, bar_mm=32., hoops=hoops, use=.6, reason=""))
        design["walls"].append(dict(pier="X6_X6-8", z_m=low, length_mm=2000., thickness_mm=wall, length_over_thickness=2000. / wall, vertical_steel_mm2=2e4,
                                    end_bars=[36, 16.], end_zone_mm=400., end_zone_required=True, horizontal_bars=[16., 150.], use=.9, reason=""))
        design["coupling_beams"].append(dict(beam="X6_gap", z_m=low + 2.3, span_m=2., depth_m=1.5, thickness_m=.5, diagonal_bars=[12, 25.],
                                             design_shear_kN=9., design_strength_kN=10., use=.9, reason=""))
    if brace:
        design["braces"].append(dict(brace="D1", z_m=0., section=brace, use=.5, reason=""))
    checks = [dict(state=s, case=f"MRSM_{s}_E_X_PM_PARALLEL_XEplus", combination="DL + 0.3 LL ± Ex", clause="3.6.1", group=g, checked=2, passed=2 if use <= 1 else 1,
                   highest_use=use, member="B1", z_m=3.8, storey=1, result="PASS" if use <= 1 else "FAIL") for s in ("ULS", "SLS") for g in ("RC beams", "RC columns")]
    storeys = [dict(state=s, storey=n, group="RC beams", checked=1, highest_use=use, member="B1", combination="DL + 0.3 LL ± Ex", case="MRSM", result="PASS")
               for s in ("ULS", "SLS") for n in (1, 2)]
    drift = [dict(state=s, axis=a, storey=n, ESM_pct=.4, MRSM_pct=.5, limit_pct=limit) for s, limit in (("ULS", 2.5), ("SLS", .6)) for a in "XY" for n in (1, 2)]
    return dict(name=name, folder=name, levels=LEVELS, slabs={1: {slab}, 2: {slab}}, design=design, checks=checks, storeys=storeys, drift=drift, devices=[], missing=[])


def test_force_pass_cannot_clear_short_pier_or_unchecked_brace_classification():
    short = _layout("M0", wall=600., brace=None)
    steel = _layout("M1")
    steel["design"]["braces"][0]["slenderness"] = 45.7
    rows = sizing.result_rows([short, steel])
    assert {r["result"] for r in rows} == {"REVIEW"}
    assert rows[0]["short_piers"] == 2 and rows[-1]["x_review"] == 1
    steel["design"]["braces"][0].update(brace_layout="Inverted V", slenderness=31.2)
    assert sizing.result_rows([steel])[0]["x_review"] == 0
    short["design"]["combinations"] = ["ULS_GRAVITY"]
    assert sizing.result_rows([short])[0]["result"] == "NOT RUN"


def test_sizes_are_listed_once_when_every_layout_has_the_same():
    rows, different = sizing.size_rows([_layout("M0", brace=None), _layout("M1"), _layout("M2")])
    assert different == [] and [r["storey"] for r in rows] == [2, 1]
    low = rows[-1]
    assert (low["beams"], low["columns"], low["slab"], low["coupling"]) == ("480 × 1000", "1100 × 1100", "150", "2.0 m × 1500 × 500")
    assert low["Wall 2.0 m long"] == "500" and low["level_m"] == 3.8
    assert low["braces"] == "M1, M2: 1 × SHS 400 × 400 × 20"


def test_a_size_that_differs_between_layouts_is_named():
    rows, different = sizing.size_rows([_layout("M0", brace=None), _layout("M1", beam=900.)])
    assert rows[0]["beams"] == "M0: 480 × 1000; M1: 480 × 900" and different == ["Beams (mm)"]


def test_the_result_counts_every_combination_and_limit():
    good, bad = _layout("M0"), _layout("M1", use=1.2)
    rows = sizing.result_rows([good, bad])
    assert [(r["layout"], r["state"], r["result"]) for r in rows] == [("M0", "ULS", "PASS"), ("M0", "SLS", "PASS"), ("M1", "ULS", "FAIL"), ("M1", "SLS", "FAIL")]
    assert (rows[0]["combinations"], rows[0]["passed"], rows[0]["highest_use"], rows[0]["drift_pct"]) == (1, 1, .9, .5)
    drifting = copy.deepcopy(good)
    drifting["drift"][0]["MRSM_pct"] = 3.
    assert sizing.result_rows([drifting])[0]["result"] == "FAIL"
    unchecked = dict(good, checks=[r for r in good["checks"] if r["state"] == "ULS"])
    assert sizing.result_rows([unchecked])[1]["result"] == "NOT RUN"


def test_steel_is_listed_for_every_size_of_a_storey():
    layout = _layout("M1")
    layout["design"]["walls"].append(dict(layout["design"]["walls"][0], length_mm=6000., thickness_mm=800., vertical_steel_mm2=9e4))
    layout["design"]["columns"].append(dict(layout["design"]["columns"][0], size_mm=1250., bars=32))
    rows = [r for r in sizing.steel_rows([layout]) if r["storey"] == 1]
    assert [(r["group"], r["size"]) for r in rows] == [
        ("RC beams", "480 × 1000"), ("RC columns", "1100 × 1100"), ("RC columns", "1250 × 1250"), ("Shear wall piers", "2000 × 500"), ("Shear wall piers", "6000 × 800"),
        ("Coupling beams", "1500 × 500"), ("Steel braces", "SHS 400 × 400 × 20")]
    assert rows[3]["use"] == .9 and rows[0]["uls"] == .9


def test_each_combination_lists_the_concrete_and_steel_members_that_pass():
    rows = sizing.combination_summary([_layout("M0"), _layout("M1", use=1.2)])
    assert rows == [("ULS", "DL + 0.3 LL ± Ex", "3 of 4, 1.20", "3 of 4, 1.20"), ("SLS", "DL + 0.3 LL ± Ex", "3 of 4, 1.20", "3 of 4, 1.20")]


def test_the_studio_window_starts_the_same_command(tmp_path, monkeypatch):
    from components.ui.opensees_studio_run_all import schedule_command

    for name in ("M1", "M0", "Notes"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(sizing, "read_layout", lambda folder, sizes_only=False: _layout(folder.name))
    args = schedule_command(tmp_path, tmp_path / "out")
    assert args[1:3] == ["-m", "components.nbc105.sizing_schedule"] and sizing.main(args[3:]) == 0
    assert '"M0",\n    "M1"' in (tmp_path / "out" / sizing.CARD).read_text(encoding="utf-8").replace("\r", "")


def test_equal_storeys_are_joined_for_the_short_table():
    rows, _ = sizing.size_rows([_layout("M0", brace=None)])
    assert [r["storeys"] for r in sizing.joined(rows)] == ["1–2"]


def test_the_workbook_and_the_report_are_written(tmp_path):
    pytest.importorskip("docx")
    layouts = [_layout("M0", brace=None), _layout("M1")]
    out = sizing.write(layouts, tmp_path / "S", compare={"Present": [_layout("M0", wall=600., brace=None)]})
    book = openpyxl.load_workbook(out / sizing.WORKBOOK, data_only=True)
    assert book.sheetnames == ["Result", "Sizes by storey", "Materials", "Steel by storey", "Load combinations", "Use by storey", "Drift", "Dampers", "Size comparison", "Basis"]
    text = " ".join(str(c.value) for row in book["Size comparison"].iter_rows() for c in row if c.value is not None)
    assert "600" in text and "Present" in text
    from docx import Document
    words = "\n".join(p.text for p in Document(out / sizing.REPORT).paragraphs)
    assert "opening" in words and "p. 76" in words and "not a design approval" in words.lower()


def test_the_schedule_names_the_concrete_and_steel_grades(tmp_path):
    first, second = _layout("M0", brace=None), _layout("M3")
    for layout in (first, second):
        layout["design"].update(steel_fy_MPa=500., **{g: [dict(r, fck_MPa=45.) for r in layout["design"][g]] for g in ("beams", "columns", "walls", "coupling_beams")})
        layout["slab_grades"] = ["M45"]
    rows = sizing.material_rows([first, second])
    assert rows[:2] == [dict(element="Beams", grade="M45"), dict(element="Columns", grade="M45")]
    assert dict(element="Slab", grade="M45") in rows and dict(element="Reinforcement bars", grade="fy 500 MPa") in rows
    assert rows[-1] == dict(element="Steel braces", grade="fy 345 MPa")
    # A layout with its own grade is named.
    second["design"]["walls"] = [dict(r, fck_MPa=60.) for r in second["design"]["walls"]]
    assert dict(element="Shear walls", grade="M0: M45; M3: M60") in sizing.material_rows([first, second])
    out = sizing.write([first, second], tmp_path / "out")
    book = openpyxl.load_workbook(out / sizing.WORKBOOK)
    assert "Materials" in book.sheetnames


def test_the_summary_says_what_passes_and_why_a_layout_is_under_review():
    plain, steel, short = _layout("M0", brace=None), _layout("M3"), _layout("M4", wall=600., brace=None)
    steel["design"]["braces"][0]["slenderness"] = 45.7
    first, *more = sizing.summary(sizing.result_rows([plain, steel]), [])
    assert "drift screens pass" in first and "§6.2 separately" in first
    assert any("M3" in line and "Annex B §6.1.1" in line and "p. 93" in line for line in more) and not any("Annex A §5.1(3)" in line for line in more)
    assert any("M4" in line and "Annex A §5.1(3)" in line for line in sizing.summary(sizing.result_rows([plain, short]), []))
    assert "1 of 4 checks" not in sizing.summary(sizing.result_rows([_layout("M0", brace=None, use=1.2), plain]), [])[0]
    assert sizing.summary(sizing.result_rows([_layout("M0", brace=None, use=1.2), plain]), [])[0].startswith("2 of 4")
