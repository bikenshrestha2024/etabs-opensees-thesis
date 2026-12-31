"""Sizes and strengths shown on the run form. [REF docs/source/components/ui/size_strengths.py.md]"""
import tkinter as tk
from tkinter import ttk

import pytest

pytest.importorskip("openseespy.opensees")

from components.model import common_sections
from components.nbc105 import brace_end
from components.ui import size_strengths as panel
from tests.test_member_strengths import BEAM, _design
from tests.test_nltha_form_layout import _window


def _plated():
    design = _design()
    design["beams"] = [BEAM, dict(BEAM, beam="B2"), dict(BEAM, beam="B3", width_mm=900., z_m=51.8)]
    design["walls"] = [dict(design["walls"][0], plate_mm=36., plate_shear_kN=13413.6, plate_use=.47)]
    design["braces"] = [dict(brace="1", section="406.4*20 CHS", D_t=20.32, gross_area_mm2=24278., yield_kN=7614., buckling_kN=7232., slenderness=25.6, use=.7, floor=13)]
    return design


def test_every_member_type_has_one_clear_size():
    cells = {name: (size, note) for name, size, note in panel.size_cells(_plated(), braces=["M1", "M3"], dampers={"M2": 20, "M6": 40})}
    assert list(cells) == ["Beams", "Columns", "Shear walls", "Steel plate", "Coupling beams", "Steel braces", "Dampers (FVD)"]
    assert cells["Beams"] == ("480 × 1,000", "900 × 1,000 at storey 13")
    assert cells["Columns"][0] == "1,100 × 1,100" and cells["Shear walls"][0] == "600"
    assert cells["Steel plate"] == ("36", "inside every wall pier")
    assert cells["Coupling beams"] == ("600 × 1,500", "clear span 2,000")
    assert cells["Steel braces"] == ("Tube 406.4 × 20", "no ribs · M1, M3")
    assert cells["Dampers (FVD)"][0].startswith("Cd 5,200") and cells["Dampers (FVD)"][1] == "20 in M2 · 40 in M6"


def test_a_layout_set_without_braces_or_dampers_says_so():
    cells = {name: size for name, size, _ in panel.size_cells(dict(_plated(), braces=[]), braces=[], dampers={})}
    assert cells["Steel braces"] == "none" and cells["Dampers (FVD)"] == "none"


def test_each_element_shows_unconfined_beside_confined():
    rows = panel.strength_rows(_plated())
    assert list(rows) == ["Beams", "Columns", "Shear walls", "Coupling beams", "Steel plate", "Steel braces", "Dampers (FVD)"]
    beam = {r["item"]: r for r in rows["Beams"] if r["size"] == "480 × 1000"}
    concrete = beam["Concrete cylinder strength (MPa)"]
    assert concrete["unconfined"] == "36.0" and float(concrete["confined"].split()[0]) > 36
    moment = beam["Moment strength, hogging (kN·m)"]
    assert float(moment["confined"].replace(",", "")) > 1000 and "1,660" in moment["remark"]
    assert float(beam["Bending beyond yield, hogging (times)"]["confined"]) > float(beam["Bending beyond yield, hogging (times)"]["unconfined"])
    web, = [r for r in rows["Shear walls"] if r["item"].startswith("Web concrete cylinder strength")]
    assert web["confined"] == "no hoops"


def test_steel_members_are_not_given_a_confined_strength():
    rows = panel.strength_rows(_plated())
    for kind in ("Steel plate", "Steel braces", "Dampers (FVD)"):
        assert rows[kind] and all(r["confined"] == "same" for r in rows[kind]), kind
    ribs, = [r for r in rows["Steel braces"] if r["item"] == "Ribs"]
    assert ribs["unconfined"] == "not needed" and "20.3" in ribs["remark"] and "24.6" in ribs["remark"] and "D1.1a" in ribs["remark"]


def test_the_round_brace_is_stocky_enough_without_ribs():
    ratio, limit = brace_end.wall_ratio(common_sections.ROUND_MM)
    assert ratio == pytest.approx(406.4 / 20) and limit == pytest.approx(.053 * 200000 / (1.25 * 345)) and ratio < limit
    thinner, lower = brace_end.wall_ratio(common_sections.ROUND_MM, "A500_C")      # a mill may roll this product 7 % thinner
    assert thinner == pytest.approx(406.4 / 18.6) and thinner < lower < limit
    assert brace_end.wall_ratio((406.4, 14))[0] > limit                              # a thin tube would need ribs or a thicker wall


def test_the_drop_downs_change_the_table():
    window = _window()
    try:
        window.withdraw()
        view = panel.Panel(ttk.Frame(window))
        view.show(_plated())
        shown = lambda: [view.table.item(i, "values") for i in view.table.get_children()]
        assert view.element.get() == "Beams" and view.size.get() == "480 × 1000" and all(r[0] == "480 × 1000" for r in shown())
        view.size.set("All sizes")
        assert {r[0] for r in shown()} == {"480 × 1000", "900 × 1000"}
        view.element.set("Steel braces")
        assert any(r[1] == "Ribs" for r in shown())
        view.show(None)
        assert not shown() and "No design" in view.note.get()
    finally:
        window.destroy()


def test_many_kinds_of_hoops_are_given_as_a_range():
    assert panel.hoop_text("12@75") == "Hoops 12 mm at 75 mm"
    assert panel.hoop_text("10@75, 10@100, 16@300") == "Hoops 10 to 16 mm at 75 to 300 mm"


def test_the_sizes_of_trial_3_are_listed_with_their_storeys():
    from itertools import accumulate

    from components.model import common_sections as common

    levels = [z / 1000 for z in accumulate(common.STOREY_MM)]
    beams = [dict(width_mm=w, depth_mm=d, z_m=levels[k - 1]) for k in range(1, 26) for (w, d), n in common.beam_schedule(k).items() for _ in range(n)]
    cells = {name: rest for name, *rest in panel.size_cells(dict(beams=beams, columns=[dict(size_mm=1300)], walls=[], coupling_beams=[]))}
    assert tuple(cells["Beams"]) == ("650 × 1,050", "650 × 950 at storeys 14 to 24; 950 × 1,150 at storeys 12, 13 and 25")
