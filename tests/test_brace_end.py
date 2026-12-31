"""Brace ends and embedded plates of the round brace. [REF docs/source/components/nbc105/brace_end.py.md]"""

from xml.etree import ElementTree
import math

import pytest

from components.nbc105 import brace_end as end

TUBE = (406.4, 20.0)


def _use(rows, name):
    return next(r["use"] for r in rows if r["check"] == name)


def test_the_connection_force_follows_nbc_annex_b_equation_3_1():
    area = math.pi * 20 * 386.4
    assert end.connection_force(TUBE) == pytest.approx(1.1 * 1.25 * 345 * area / 1e3)
    assert end.connection_force(TUBE) == pytest.approx(11517, abs=2)


def test_shear_lag_of_a_slotted_round_tube_is_the_printed_formula():
    x, u = end.shear_lag(TUBE, plate=40, length=750)
    radius = (406.4 - 20) / 2
    angle = math.acos(20 / radius)
    assert x == pytest.approx(radius * math.sin(angle) / angle - 20)
    assert u == pytest.approx((1 + (x / 750) ** 3.2) ** -10)
    assert end.shear_lag(TUBE, plate=40, length=300)[1] < u


def test_the_proposed_tube_end_passes_and_a_short_weld_fails():
    rows = end.tube_end(TUBE)
    assert max(r["use"] for r in rows) <= 1
    assert _use(end.tube_end(TUBE, length=500), "Weld along the slots") > 1


def test_without_side_plates_the_slotted_section_is_weaker_than_the_tube():
    assert _use(end.tube_end(TUBE, side=(0, 0)), "Slotted tube with side plates") > 1
    assert _use(end.tube_end(TUBE), "Slotted tube with side plates") <= 1


def test_a_heavier_tube_needs_a_stronger_gusset_and_more_studs():
    light, heavy = (406.4, 19.05), (406.4, 25.0)
    assert _use(end.tube_end(light), "Gusset plate in tension") < _use(end.tube_end(heavy), "Gusset plate in tension")
    assert all(a["use"] < b["use"] for a, b in zip(end.embedded_plate(light), end.embedded_plate(heavy)))


def test_every_stud_carries_its_share_and_the_group_balances_the_force():
    force, moment = (9000., -4000.), 3000.
    x, z, h, v = end.stud_forces(4000, 800, 125, force, moment)
    assert 2 * h.sum() == pytest.approx(force[0]) and 2 * v.sum() == pytest.approx(force[1])
    assert 2 * (x * v - z * h).sum() / 1e3 == pytest.approx(moment)


def test_the_embedded_plate_covers_both_stages_of_a_brace_pair():
    rows = end.embedded_plate(TUBE)
    assert {r["check"] for r in rows} == {"Studs, both braces at full force", "Studs, after one brace has buckled", "Studs, one brace alone"}
    assert max(r["use"] for r in rows) <= 1
    assert max(r["use"] for r in end.embedded_plate(TUBE, length=2400)) > 1


def test_the_wall_plate_uses_the_shared_stud_rule():
    from components.model.common_sections import PLATE
    from components.nbc105 import p28_connectors as stud
    from components.nbc105.chs457_plate import connector

    rows = end.wall_plate(150)
    studs = [r for r in rows if r["check"].startswith("Studs")]
    assert [r["use"] for r in studs] == [pytest.approx(connector(w, h, 150)["steel_ratio"] * 1e3 * PLATE / stud.T) for w, h in end.PIERS_MM]
    assert max(r["use"] for r in rows) <= 1


def test_the_thick_plate_of_the_lower_storeys_has_its_own_studs_and_welds():
    """55 mm in storeys 1 to 5. The details of the 36 mm plate would be over their strength there."""
    from components.model.common_sections import LOWER_PLATE

    lower = end.wall_plate(end.LOWER_PITCH_MM, LOWER_PLATE, end.LOWER_WELD_MM)
    assert max(r["use"] for r in lower) == pytest.approx(.97, abs=.01)
    before = end.wall_plate(end.WALL_PITCH_MM, LOWER_PLATE, end.EDGE_WELD_MM)
    assert max(r["use"] for r in before if r["check"].startswith("Studs")) == pytest.approx(1.41, abs=.02)
    assert max(r["use"] for r in before if not r["check"].startswith("Studs")) == pytest.approx(1.46, abs=.02)
    both = end.wall_plates()
    assert len(both) == 2 * len(lower) and max(r["use"] for r in both) <= 1
    assert sum("55 mm plate, storeys 1 to 5" in r["check"] for r in both) == len(lower)


def test_every_row_names_its_clause_and_page():
    for r in end.tube_end(TUBE) + end.embedded_plate(TUBE) + end.wall_plate(150):
        assert "p. " in r["rule"] and r["use"] == pytest.approx(r["demand"] / r["strength"])


def test_the_parts_to_build_follow_the_checked_sizes():
    found = dict(end.parts((406.4, 20.0)))
    assert "40 mm" in found["Gusset plate"] and "750 mm" in found["Welds between tube and gusset"]
    assert "two 130 × 16 mm" in found["Side plates over the slots"].lower()
    studs = 2 * len(end.stud_forces(4000., 800., 125., (0., 0.), 0.)[0])
    assert f"{studs} studs" in found["Plate inside the beam"] and "150 mm" in found["Studs on the wall plate"]


def test_the_drawing_is_valid_and_shows_every_stud():
    root = ElementTree.fromstring(end.drawing((406.4, 20.0)))
    name = "{http://www.w3.org/2000/svg}"
    assert len(root.findall(name + "circle")) == len(end.stud_forces(4000., 800., 125., (0., 0.), 0.)[0])
    words = " ".join(t.text for t in root.findall(name + "text"))
    assert "Tube 406.4 × 20 mm" in words and "750 mm" in words and "310 studs" in words
