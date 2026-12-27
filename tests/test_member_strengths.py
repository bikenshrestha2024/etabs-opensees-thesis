"""Confined and unconfined strengths of the designed members. [REF docs/source/components/nbc105/member_strengths.py.md]"""
import json

import openpyxl
import pytest

ops = pytest.importorskip("openseespy.opensees")

from components.nbc105 import member_strengths as strengths, sizing_schedule as sizing
from components.nonlinear_time_history.designed_reinforcement import DesignedModel
from tests.test_sizing_schedule import _layout

COVER = dict(BEAM=25., COLUMN=40., WALL=40.)
HOOPS = dict(hoop_mm=10., spacing_mm=100., legs=4, reason="")
BEAM = dict(beam="B1", z_m=3.8, width_mm=480., depth_mm=1000., fck_MPa=45., top=[8, 25., 1], bottom=[10, 20., 2], side=[2, 16.], hoops=HOOPS, segments=[0],
            use=.98, Mr_hogging_kNm=1660., Mr_sagging_kNm=1360., reason="")
COLUMN = dict(column="C1", z_m=0., size_mm=1100., fck_MPa=45., bars=40, bars_per_side=11, bar_mm=32., bundle=1, corner_bars=0, hoops=dict(HOOPS, legs=8), segment=1,
              use=.5, N_kN=16000., Mr_kNm=6700., reason="")
WALL = dict(pier="P", z_m=0., fck_MPa=45., length_mm=2000., thickness_mm=600., end_zone_mm=400., end_bars=[12, 32.], end_hoops=dict(hoop_mm=16., link_mm=150., spacing_mm=100.),
            horizontal_ratio=.0105, web_ratio=.0105, end_ratio=.04, web_bars=[20., 100.], use=.7, reason="", vertical_steel_mm2=2e4, length_over_thickness=3.3,
            end_zone_required=True, horizontal_bars=[20., 100.])
HEADER = dict(beam="H", z_m=2.3, fck_MPa=45., span_m=2., depth_m=1.5, thickness_m=.6, diagonal_bars=[21, 25.], diagonal_columns=3, diagonal_cage_mm=[157., 357.],
              diagonal_hoops_mm=[16., 50, 2], use=.99, reason="", design_shear_kN=9., design_strength_kN=10., diagonal_angle_deg=26.)


def _design(**change):
    return dict(dict(steel_fy_MPa=500., cover_mm=COVER, beams=[BEAM], columns=[COLUMN], walls=[WALL], coupling_beams=[HEADER]), **change)


@pytest.fixture
def space():
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    yield
    ops.wipe()


def test_the_table_shows_the_concrete_that_the_nonlinear_model_uses(space, monkeypatch):
    from components.nonlinear_time_history import wall_boundary_mapping

    monkeypatch.setattr(wall_boundary_mapping, "node_derived_pier_layout", lambda *a: dict(piers=[dict(id="P", source_shell_indices=[0])]))
    model = DesignedModel(ops, _design())
    model.frames(dict(frames=[dict(category="BEAM", object="1"), dict(category="COLUMN", object="2")]))
    model.walls({}, "x")
    used = {r["kind"]: r for r in model.rows}
    table = {r["element"]: r for r in strengths.concrete_rows(_design())}
    for name, kind in (("Beams", "BEAM"), ("Columns", "COLUMN"), ("Wall ends", "WALL_END_ZONE")):
        assert table[name]["fcc_low_MPa"] == table[name]["fcc_high_MPa"] == pytest.approx(used[kind]["fcc_MPa"])
        assert table[name]["ecu_low_pct"] == pytest.approx(100 * used[kind]["eps_cu"])
    assert used["BEAM"]["eps_cover_lost"] * 100 == table["Beams"]["lost_pct"]


def test_one_concrete_has_three_strengths_and_each_is_named():
    beam, = [r for r in strengths.concrete_rows(_design()) if r["element"] == "Beams"]
    assert (beam["fck_MPa"], beam["cylinder_MPa"]) == (45., 36.) and beam["design_MPa"] == pytest.approx(.67 * 45 / 1.5)
    assert beam["fcc_low_MPa"] > beam["cylinder_MPa"] and beam["size"] == "480 × 1000"


def test_a_wall_web_and_a_coupling_beam_shell_stay_unconfined():
    rows = {r["element"]: r for r in strengths.concrete_rows(_design())}
    assert rows["Wall webs"]["fcc_low_MPa"] is None and rows["Wall webs"]["ecu_low_pct"] is None
    assert rows["Coupling beam diagonals"]["fcc_low_MPa"] > 36.


def test_a_pier_without_end_bars_has_no_confined_end():
    rows = {r["element"] for r in strengths.concrete_rows(_design(walls=[dict(WALL, end_bars=None, end_hoops=None)]))}
    assert "Wall webs" in rows and "Wall ends" not in rows


def test_the_range_covers_every_hoop_layout_of_one_size():
    wide = dict(BEAM, beam="B2", hoops=dict(HOOPS, spacing_mm=300.))
    beam, = [r for r in strengths.concrete_rows(_design(beams=[BEAM, wide])) if r["element"] == "Beams"]
    assert beam["members"] == 2 and beam["fcc_low_MPa"] < beam["fcc_high_MPa"] and beam["ecu_low_pct"] < beam["ecu_high_pct"]


def test_hoops_add_ductility_and_the_section_reaches_its_design_moment():
    rows = strengths.moment_rows(_design())
    assert [(r["element"], r["direction"]) for r in rows] == [("Beams", "Hogging"), ("Beams", "Sagging"), ("Columns", "Either axis")]
    for r in rows:
        assert r["ended_by"] in ("core crushing", "bar strain 0.05")
        assert r["design_kNm"] <= r["plain_kNm"] * 1.02, r
        assert r["confined_kNm"] >= .99 * r["plain_kNm"] and r["confined_ductility"] > 1.3 * r["plain_ductility"], r
    assert rows[0]["plain_kNm"] > rows[1]["plain_kNm"]                       # more steel at the top
    assert rows[2]["axial_kN"] == 16000.


def test_sections_with_saved_bar_places_use_them():
    """The Depth650 columns name the centre of every bar instead of one diameter for all. Their squash load is given too."""
    places = [[x, y, 36.] for x in (-576., 0., 576.) for y in (-576., 0., 576.) if x or y]
    steel = 8 * 3.141592653589793 / 4 * 36 ** 2
    column = {k: v for k, v in COLUMN.items() if k not in ("bar_mm", "bundle", "corner_bars")} | dict(
        size_mm=1300., longitudinal_fy_MPa=550., bars=8, bars_per_side=3, n36=8, n40=0, largest_bar_mm=36., steel_mm2=steel, steel_ratio=steel / 1300 ** 2,
        section_bar_centres_mm=places, hoops=dict(HOOPS, hoop_mm=12., spacing_mm=75., legs=3))
    design = _design(steel_fy_MPa=550., columns=[column])
    row = next(r for r in strengths.concrete_rows(design) if r["element"] == "Columns")
    assert row["size"] == "1300 × 1300" and row["fcc_low_MPa"] > row["cylinder_MPa"]
    row, = [r for r in strengths.moment_rows(design) if r["element"] == "Columns"]
    core = (1300. - 2 * 46) ** 2
    assert row["plain_axial_kN"] == pytest.approx((36 * (1300 ** 2 - steel) + 550 * steel) / 1e3, rel=1e-3)
    assert row["confined_axial_kN"] == pytest.approx((strengths.concrete_rows(design)[1]["fcc_low_MPa"] * (core - steel) + 550 * steel) / 1e3, rel=1e-3)


def test_a_bar_is_never_strained_past_its_limit():
    """A section in tension has little concrete in compression, so its bars reach their limit first."""
    pulled = dict(COLUMN, column="C2", N_kN=-3600., use=.9)
    rows = [r for r in strengths.moment_rows(_design(columns=[COLUMN, pulled])) if r["element"] == "Columns"]
    assert [(r["member"], r["reason"]) for r in rows] == [("C2", "highest use"), ("C1", "largest compression")]
    assert rows[0]["ended_by"] == "bar strain 0.05" and rows[0]["confined_curvature"] * .4 < .05
    assert rows[1]["ended_by"] == "core crushing"


def test_the_size_report_carries_both_tables(tmp_path):
    layouts = [_layout(name, brace=None) for name in ("M0", "M1")]
    for layout in layouts:
        layout["design"] = _design(braces=[])
    found = sizing.tables(layouts)
    assert [r["element"] for r in found["Concrete strengths"].rows][:2] == ["Beams", "Columns"]
    assert {r["layouts"] for r in found["Concrete strengths"].rows} == {"M0, M1"}
    assert len(found["Moment strengths"].rows) == 3
    out = sizing.write(layouts, tmp_path / "S")
    book = openpyxl.load_workbook(out / sizing.WORKBOOK, data_only=True)
    assert {"Concrete strengths", "Moment strengths"} <= set(book.sheetnames)
    docx = pytest.importorskip("docx")
    words = "\n".join(p.text for p in docx.Document(out / sizing.REPORT).paragraphs)
    assert "three strengths" in words


def test_the_size_page_of_the_gui_and_both_studios_shows_the_same_strengths(tmp_path):
    from types import SimpleNamespace
    from components.nbc105.reinforcement_design import DESIGN, STATE
    from components.ui import element_sizes

    case = SimpleNamespace(root=tmp_path / "M1", model_sha256="a" * 64)
    rows = [(1, "Beam", "B1", "480 × 1000", "M45", 1)]
    case.root.mkdir()
    assert "Confined" not in element_sizes.page(case, rows)
    folder = case.root / "09_SOFTWARE_DIAGNOSTICS" / STATE / "20261226_000000"
    folder.mkdir(parents=True)
    (folder / DESIGN).write_text(json.dumps(_design(model_sha256=case.model_sha256)), encoding="utf-8")
    text = element_sizes.page(case, rows)
    beam = strengths.concrete_rows(_design())[0]
    assert "Confined" in text and "Coupling beam diagonals" in text and f"{beam['fcc_low_MPa']:.1f}" in text
    assert "#sizes tbody tr" in text                                          # the filters touch the size list only


def test_an_old_design_without_grades_leaves_the_tables_out():
    assert "Concrete strengths" not in sizing.tables([_layout("M0", brace=None)])
