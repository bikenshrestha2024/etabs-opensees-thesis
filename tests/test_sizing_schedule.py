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
    assert book.sheetnames == ["Result", "Sizes by storey", "Materials", "Steel by storey", "Members", "Load combinations", "Use by storey", "Drift", "Dampers", "Size comparison", "Basis"]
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
    assert "drift screens pass" in first and "§§6.1–6.2" in first
    assert any("M3" in line and "Annex B §6.1.1" in line and "p. 93" in line for line in more) and not any("Annex A §5.1(3)" in line for line in more)
    assert any("M4" in line and "Annex A §5.1(3)" in line for line in sizing.summary(sizing.result_rows([plain, short]), []))
    assert "1 of 4 checks" not in sizing.summary(sizing.result_rows([_layout("M0", brace=None, use=1.2), plain]), [])[0]
    assert sizing.summary(sizing.result_rows([_layout("M0", brace=None, use=1.2), plain]), [])[0].startswith("2 of 4")


def test_the_schedule_shows_forces_cover_and_steel_percentage_of_the_governing_members(tmp_path):
    from components.nbc105.member_design_table import COLUMNS

    def row(member, use, **more):
        found = dict.fromkeys(COLUMNS, "")
        found.update(group="Beam", member=member, part="Start top", z_m="3.8", size_mm="480 x 1000", P_tension_kN="10.5", M_major_kNm="900", clear_cover_mm="25",
                     bars="6 T25", steel_needed_mm2="2500", steel_provided_mm2="2945", steel_pct="0.65", use=str(use), result="PASS")
        return found | more
    first, second = _layout("M0", brace=None), _layout("M1")
    first["members"] = [row("7", .4), row("8", .9), row("8", .5, part="Start bottom"), row("9", .3, z_m="7.6")]
    second["members"] = [row("5", 1.2, result="FAIL", use_at_2_75E="1.4"), row("6", .2)]
    found = sizing.member_rows([first, second])
    assert [(r["layout"], r["storey"], r["part"], r["member"], r["members"], r["failed"]) for r in found] == [
        ("M0", 1, "Start top", "8", 2, 0), ("M0", 1, "Start bottom", "8", 1, 0), ("M0", 2, "Start top", "9", 1, 0), ("M1", 1, "Start top", "5", 2, 1)]
    assert found[0]["steel_pct"] == .65 and found[0]["bars"] == "6 T25" and found[0]["use_at_2_75E"] is None and found[-1]["use_at_2_75E"] == 1.4
    out = sizing.write([first, second], tmp_path / "out")
    sheet = openpyxl.load_workbook(out / sizing.WORKBOOK)["Members"]
    words = " ".join(str(c.value) for r in sheet.iter_rows() for c in r if c.value is not None)
    assert "Clear cover (mm)" in words and "Steel (%)" in words and "Axial tension (kN)" in words and "Torsion (kNm)" in words
    assert len((out / "Member_Design_M0.csv").read_text(encoding="utf-8-sig").splitlines()) == 5


def test_the_wall_length_belongs_to_the_wall_and_the_coupling_beam_only_spans_the_opening():
    """The X wall is 12 m long. A coupling beam is only the part above a door, so it has its own table."""
    walls = [dict(wall_length_mm=12000., length_mm=2000., thickness_mm=600.), dict(wall_length_mm=6000., length_mm=6000., thickness_mm=600.)]
    beam = dict(span_m=2., depth_m=1.5, thickness_m=.6, joined_wall_mm=[600., 600.])
    rows = sizing.wall_part_rows([dict(design=dict(walls=walls, coupling_beams=[beam]))])
    assert [(r["whole_mm"], r["length_mm"], r["thickness_mm"], r["result"]) for r in rows] == [(12000., 2000., 600., "PASS"), (6000., 6000., 600., "PASS")]
    beams = sizing.coupling_beam_rows([dict(design=dict(walls=walls, coupling_beams=[beam, beam]))])
    assert beams == [dict(span_mm=2000., depth_mm=1500., width_mm=600., joined="600 and 600", beams=2, result="PASS")]
    wide = dict(beam, joined_wall_mm=[500., 1000.])
    assert sizing.coupling_beam_rows([dict(design=dict(walls=walls, coupling_beams=[wide]))])[0]["result"] == "FAIL"
    assert rows[0]["wall_ratio"] == 20.
    old = dict(length_mm=2000., thickness_mm=600.)                      # a design saved earlier has only the pier
    assert sizing.wall_part_rows([dict(design=dict(walls=[old], coupling_beams=[]))])[0]["result"] == "FAIL"


def test_slabs_joints_and_dampers_are_listed_with_their_storey(tmp_path):
    layout = _layout("M2", brace=None)
    base = dict(size_mm="", bars="", hoops="", use=".5", result="PASS", reason="", clause="c", governing_case="g", member="7", part="p")
    layout["members"] = [dict(base, group=g, z_m=str(z)) for g, z in (("Slab", 7.6), ("Beam-column joint", 3.8), ("Viscous damper", 7.6), ("Column", 0.))]
    assert [(r["group"], r["storey"]) for r in sizing.member_rows([layout])] == [("Beam-column joint", 1), ("Column", 1), ("Slab", 2), ("Viscous damper", 2)]
    panel = dict(slab="S1", z_m=3.8, lx_m=6., ly_m=6., thickness_mm=140., case=7, bending_use=.9, shear_use=.5, deflection_mm=18.5, deflection_limit_mm=22.5,
                 later_deflection_mm=15., later_deflection_limit_mm=16.1, frequency_Hz=8.8, use=.93, reason="")
    layout["design"]["slabs"] = [dict(panel, slab="S0", use=.4), panel, dict(panel, slab="S2", lx_m=4.)]
    layout["design"]["dampers"] = [dict(layout="M2", axis="X", storey="13", legs=8, Cd=5200., alpha=.4, K_kN_m=362478., demand_from="Nonlinear run, Kobe XY ULS", peak_force_kN=1850.,
                                        peak_stroke_mm=21., design_force_kN=2366., rated_force_kN=3000., design_stroke_mm=37., rated_stroke_mm=125., use=.79, reason="",
                                        beam_pull_each_side_kN=1466., post_axial_kN=1857.)]
    slabs = sizing.slab_rows([layout, _layout("M0")])
    assert [(r["panel"], r["case"], r["panels"], r["use"], r["result"]) for r in slabs] == [("4.0 × 6.0", 7, 1, .93, "PASS"), ("6.0 × 6.0", 7, 2, .93, "PASS")]
    sheets = sizing.tables([layout])
    assert sheets["Slabs"].rows == slabs and sheets["Damper sizing"].rows[0]["result"] == "PASS"
    sizing.write([layout], tmp_path / "out")
    book = openpyxl.load_workbook(tmp_path / "out" / sizing.WORKBOOK)
    assert {"Slabs", "Damper sizing"} <= set(book.sheetnames)
